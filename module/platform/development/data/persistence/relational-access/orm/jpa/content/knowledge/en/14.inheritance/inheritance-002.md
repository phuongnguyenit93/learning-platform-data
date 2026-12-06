# Reusing Mappings with `@MappedSuperclass`

## 1. Why is mapping reuse needed in JPA?

In applications using Jakarta Persistence (JPA), many entities that are not the same kind of business entity still share similar attributes and persistence rules. For example, `Product`, `Customer`, and `Invoice` might all need:

- A primary key attribute `id`.
- Creation timestamp `createdAt` and update timestamp `updatedAt`.
- A `version` column to control concurrent updates.
- Lifecycle callback methods such as `@PrePersist` and `@PreUpdate`.
- Column declaration conventions such as `nullable = false` or `updatable = false`.

If you copy all of these annotations and methods into every entity, maintenance easily diverges: one entity uses `created_at`, another names it `create_time`; one entity has `@Version`, another forgets it; or two timestamp-updating methods behave differently.

Java allows using **class inheritance**, while JPA provides **`@MappedSuperclass`** so that the attribute mappings of the superclass are **applied to the child entities**.

Example:

```text
                  @MappedSuperclass
                     AuditedRecord
                 /       |        \
                /        |         \
               v         v          v
         @Entity     @Entity      @Entity
          Product     Customer     Invoice
             |           |           |
             v           v           v
         products     customers     invoices
            table       table        table

No AuditedRecord table exists.
No separate entity named AuditedRecord exists.
```

**Core meaning:** `@MappedSuperclass` is a mechanism for **reusing mapping metadata and Java code** across different entities. It **does not create a parent entity with an independent identity**, does not automatically generate a separate table for the superclass, and **does not establish polymorphic inheritance at the JPA entity level**.

This lesson clarifies how to declare it, how attributes are mapped to child tables, how to override metadata, and when not to use `@MappedSuperclass`.

## 2. How does `@MappedSuperclass` work?

### 2.1. Annotation and meaning

```java
import jakarta.persistence.MappedSuperclass;

@MappedSuperclass
public abstract class AuditedRecord {
    // Attributes and mappings to be inherited by child entities.
}
```

JPA treats this class as a **source of persistence metadata**, not an entity that can be persisted independently.

If an entity extends it:

```java
@Entity
@Table(name = "products")
public class Product extends AuditedRecord {
    // Fields specific to Product.
}
```

then the persistent attributes in `AuditedRecord` are treated as part of `Product`'s mapping. Ordinarily, their columns reside in the **`products` table**, not in a table for the superclass.

If `Customer extends AuditedRecord`, the same attributes are mapped into the **`customers` table**. The same Java declaration is reused to describe multiple physical tables.

### 2.2. What `@MappedSuperclass` can pass down to child entities

A mapped superclass can declare:

| Element | Example | When inherited by a child entity |
|---|---|---|
| Basic attributes | `@Column String createdBy` | Becomes a column in the child entity's table |
| Primary key | `@Id Long id` | The child entity uses the inherited identifier |
| Key generation | `@GeneratedValue` | The provider uses the corresponding key generation strategy per entity/schema |
| Optimistic locking | `@Version long version` | Version column resides in the child entity's table |
| Relationships | `@ManyToOne UserAccount owner` | Association is inherited; FK resides according to each child entity's mapping |
| Embedded attributes | `@Embedded Address address` | Embeddable components are mapped in the child table |
| Lifecycle callbacks | `@PrePersist`, `@PreUpdate` | Callbacks apply when the child entity is managed |
| Shared Java methods | Getters, validation helpers | Inherited in Java as usual |

`@MappedSuperclass` does not force all child entities to have the same business structure; it only shares what is genuinely common. Child entities still have their own fields, relationships, constraints, and tables.

### 2.3. What it does **not** create

- No persistence identity for the mapped superclass itself.
- No table for the mapped superclass by default.
- Does not create `SINGLE_TABLE` or `JOINED` polymorphic inheritance like an `@Entity` root.
- Does not make `EntityManager.find(AuditedRecord.class, id)` a valid operation.
- Does not allow standard JPQL to query `from AuditedRecord` as an entity.
- Does not allow a `@ManyToOne` association to point to the mapped superclass as a polymorphic entity target.

Java can still assign a `Product` to a variable of type `AuditedRecord` or invoke inherited methods. However, **Java polymorphism** and **JPA entity query polymorphism** are two different concepts.

## 3. Complete example: sharing ID, version, and audit timestamps

We use two separate tables: `products` and `customers`. Each table has a primary key, version, created timestamp, and updated timestamp column.

### 3.1. The mapped superclass

**`src/main/java/com/example/shop/domain/AuditedRecord.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Version;

import java.time.Instant;

@MappedSuperclass
public abstract class AuditedRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", nullable = false, updatable = false)
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    @Column(
        name = "created_at",
        nullable = false,
        updatable = false
    )
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected AuditedRecord() {
        // Constructor for entity subclasses and JPA.
    }

    public Long getId() {
        return id;
    }

    public long getVersion() {
        return version;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    @PrePersist
    protected void beforeInsert() {
        Instant now = Instant.now();

        if (createdAt == null) {
            createdAt = now;
        }
        updatedAt = now;
    }

    @PreUpdate
    protected void beforeUpdate() {
        updatedAt = Instant.now();
    }
}
```

Explanation:

1. **`@MappedSuperclass`** indicates this is a mapping source for child entities to inherit.
2. **`@Id` + `@GeneratedValue(IDENTITY)`** applies a shared primary key strategy. Each child table must have an `id` column and a compatible identity mechanism.
3. **`@Version`** allows JPA to check and update the version when an entity is written using optimistic locking.
4. **`@Column`** describes the audit attributes residing in the child entity's table.
5. **`@PrePersist` / `@PreUpdate`** shares the logic to assign timestamps when JPA triggers the corresponding lifecycle events.
6. Getter methods are inherited; business code does not need to repeat them in each entity.

The example uses `Instant.now()` directly for brevity. In systems requiring time testing, clock policy synchronization, or database-determined timestamps, the timestamp assignment mechanism can be moved to a service/listener/database according to an explicit design.

**Important:** `createdAt`, `updatedAt`, and `version` are states **of each child entity**, not the state of a separate "AuditedRecord row".

### 3.2. Child entity `Product`

**`Product.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product extends AuditedRecord {

    @Column(name = "sku", nullable = false,
            unique = true, length = 64)
    private String sku;

    @Column(name = "name", nullable = false, length = 160)
    private String name;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected Product() {
    }

    public Product(
            String sku,
            String name,
            BigDecimal unitPrice) {

        this.sku = Objects.requireNonNull(sku);
        this.name = Objects.requireNonNull(name);
        this.unitPrice = Objects.requireNonNull(unitPrice);
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null || nextPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Unit price must be non-negative");
        }
        this.unitPrice = nextPrice;
    }
}
```

`Product` has no separate `id`, `version`, `createdAt`, or `updatedAt` fields, yet JPA knows how to map them because the class extends `AuditedRecord`.

Java code can call:

```java
Product product = entityManager.find(Product.class, 7L);

Long id = product.getId();
long version = product.getVersion();
Instant createdAt = product.getCreatedAt();
```

The provider determines that `Product.class` corresponds to the `products` table, then reads both Product-specific columns and columns inherited from the superclass.

### 3.3. Child entity `Customer`

**`Customer.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "customers")
public class Customer extends AuditedRecord {

    @Column(name = "email", nullable = false,
            unique = true, length = 255)
    private String email;

    @Column(name = "display_name",
            nullable = false, length = 120)
    private String displayName;

    protected Customer() {
    }

    public Customer(String email, String displayName) {
        this.email = Objects.requireNonNull(email);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public String getEmail() {
        return email;
    }

    public void changeDisplayName(String nextName) {
        this.displayName = Objects.requireNonNull(nextName);
    }
}
```

`Product` and `Customer` share the audit mapping, but have separate tables and lifecycles.

### 3.4. Corresponding database schema

Example with PostgreSQL:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    row_version BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,

    sku VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL
);

CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    row_version BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,

    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);
```

There is no command:

```sql
-- No separate table needed just for declaring @MappedSuperclass:
CREATE TABLE audited_records (...);
```

The `id`, `row_version`, `created_at`, and `updated_at` columns are **physically repeated** in both tables. What is reused is the **mapping definition in Java code**, not a shared relational table.

This is also the biggest difference compared to `@Entity` inheritance using the `JOINED` strategy, which can use a root table containing shared columns.

### 3.5. Persist operations and version control

Suppose `em` is an `EntityManager` with a `RESOURCE_LOCAL` transaction:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    Product product = new Product(
        "KEYBOARD-01",
        "Mechanical Keyboard",
        new BigDecimal("890000.00")
    );

    em.persist(product);
    tx.commit();

    System.out.println(product.getId());
    System.out.println(product.getCreatedAt());
    System.out.println(product.getVersion());
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

The snippet uses `java.math.BigDecimal` and `jakarta.persistence.EntityTransaction`. With JTA or Spring-managed transactions, transaction management differs.

When persisting the entity, the provider uses the inherited mapping and executes the `@PrePersist` callback to set the timestamps. The `id` key is generated via the identity mechanism; the exact moment the ID is known depends on the INSERT operation/provider. The `@Version` field is managed by the provider and should not be updated manually in business code.

When modifying `unitPrice` on a managed Product, an equivalent SQL statement might be:

```sql
UPDATE products
SET unit_price = ?,
    updated_at = ?,
    row_version = ?
WHERE id = ?
  AND row_version = ?;
```

If the version has been changed by another transaction, the ORM can throw an optimistic locking exception during synchronization. The exact SQL and how version values are assigned belong to the provider; the example illustrates the version comparison principle.

## 4. How does `@MappedSuperclass` differ from `@Entity` inheritance?

Both approaches use Java `extends`, but **their persistence semantics differ**.

### 4.1. Mapped superclass: configuration reuse

```java
@MappedSuperclass
public abstract class AuditedRecord {
    @Id
    private Long id;
}

@Entity
public class Product extends AuditedRecord {}

@Entity
public class Customer extends AuditedRecord {}
```

Consequences:

- `Product` and `Customer` are **two distinct entity types**.
- `AuditedRecord` cannot be queried as an entity.
- There is no automatic root table containing shared rows of Product and Customer.
- There is no default polymorphic query returning both Product and Customer via the mapped superclass.
- Subtypes can have the same ID value, such as Product #1 and Customer #1, while remaining completely different entities.

### 4.2. Entity inheritance: true polymorphic model

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {

    @Id
    private Long id;

    private BigDecimal amount;
}

@Entity
public class CardPayment extends Payment {
    private String cardLastFour;
}

@Entity
public class BankPayment extends Payment {
    private String bankReference;
}
```

With `@Entity` root `Payment`, JPA can manage entity inheritance relationships and polymorphic queries:

```jpql
select p
from Payment p
where p.amount > :minimum
```

Depending on `InheritanceType`, the schema can consist of a root table and subtype tables (`JOINED`), a single table (`SINGLE_TABLE`), or a table per concrete class (`TABLE_PER_CLASS`). The provider handles polymorphism through the entity hierarchy's metadata.

### 4.3. Comparison table

| Aspect | `@MappedSuperclass` | `@Entity` root + `@Inheritance` |
|---|---|---|
| Is the superclass a JPA entity? | **No** | **Yes** |
| Does the superclass have its own table? | **No table just for being a mapped superclass** | Depends on the inheritance strategy |
| Inherits fields, mappings, and methods? | Yes | Yes |
| `EntityManager.find(Base.class, id)` | Invalid for a mapped superclass | Valid if Base is an entity, with corresponding data |
| JPQL `from Base` | Invalid | Valid, can be a polymorphic query |
| Association pointing to Base | Cannot use Base as an entity target | Can use the entity root when appropriate |
| Discriminator/hierarchy queries | Not created automatically | Can be used according to strategy |
| Suitable for | Audits, ID conventions, timestamps, and shared fields among independent entities | Subtypes that are kinds of **the same entity concept** |
| Where inherited data is stored | In the child entity's table | According to `SINGLE_TABLE/JOINED/TABLE_PER_CLASS` strategy |

**A sign for choosing:** if the business needs to ask "return every `Payment` regardless of payment type" or has a `Transaction → Payment` relationship whose target has multiple subtypes, `@Entity` inheritance is more suitable. If you only want `Product` and `Customer` to both have `createdAt`, `@MappedSuperclass` is usually lighter.

### 4.4. `@Inheritance` does not turn a mapped superclass into an entity

An example of an improper design:

```java
@MappedSuperclass
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class SharedRecord {
    // Assuming there is a root table with a JOINED hierarchy.
}
```

The `@Inheritance` strategy is defined for an **entity inheritance hierarchy**; it does not turn a `@MappedSuperclass` class into an entity root. If you need a parent entity with persistence identity and polymorphic querying, you must model it as `@Entity`.

## 5. Overriding inherited columns with `@AttributeOverride`

One benefit of a mapped superclass is sharing Java structure while allowing each child entity to **adjust mapping metadata**.

Suppose an existing `customers` table has a `registered_at` column, while `products` uses `created_at`. We still want to use the Java property `createdAt` in the superclass.

### 5.1. Renaming a column in a child entity

```java
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
@AttributeOverride(
    name = "createdAt",
    column = @Column(
        name = "registered_at",
        nullable = false,
        updatable = false
    )
)
public class Customer extends AuditedRecord {
    // Fields of Customer...
}
```

Explanation:

- `name = "createdAt"` is the **inherited Java attribute name**, not the SQL column name.
- `column = @Column(name = "registered_at", ...)` replaces the column metadata for the **Customer.createdAt** mapping.
- `Product.createdAt` continues to use `created_at` from the superclass.
- The `getCreatedAt()` getter still exists on both entities; business logic does not need to know the physical column names differ.

The corresponding schema for Customer requires:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    row_version BIGINT NOT NULL,
    registered_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);
```

This is an **alternative** Customer schema to the previous example, not adding both `registered_at` and `created_at` for the same attribute without reason.

### 5.2. Overriding multiple attributes

If a child entity needs to change both `createdAt` and `updatedAt`:

```java
@Entity
@AttributeOverrides({
    @AttributeOverride(
        name = "createdAt",
        column = @Column(name = "inserted_on",
                         nullable = false, updatable = false)
    ),
    @AttributeOverride(
        name = "updatedAt",
        column = @Column(name = "changed_on",
                         nullable = false)
    )
})
public class LegacyDocument extends AuditedRecord {
    // ...
}
```

Import `jakarta.persistence.AttributeOverrides` and `AttributeOverride` when using this snippet.

**`@AttributeOverride` changes column configuration, not callback rules or Java fields**. `beforeInsert()` in the mapped superclass still assigns `createdAt`/`updatedAt` as before.

### 5.3. What to override and what not to override?

`@AttributeOverride` is primarily used for column mapping metadata of basic/embedded attributes. It is not a mechanism to "replace any inherited annotation":

- Do not use it to change `@Id` to a different attribute.
- Do not use it to arbitrarily reselect a `@GeneratedValue`/generator per entity.
- Does not turn a mapped superclass into an entity.
- Does not change the business semantics of the field.
- Does not replace `@AssociationOverride` for relationships needing to change a join column/join table.

When child entity schemas differ too much, forcing everything into one mapped superclass can create countless overrides. In that case, consider **narrowing the shared metadata** and letting each entity declare its own mappings.

## 6. Reusing relationships and changing join columns with `@AssociationOverride`

A mapped superclass does not only hold scalar fields. It can declare an association that many child entities need to share.

For example, several administrative entities store the user who created the record, referencing `UserAccount`.

### 6.1. Superclass holding the relationship

```java
package com.example.shop.domain;

import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MappedSuperclass;

@MappedSuperclass
public abstract class CreatedByUser {

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "created_by_user_id", nullable = false)
    private UserAccount createdBy;

    protected CreatedByUser() {
    }

    protected CreatedByUser(UserAccount createdBy) {
        this.createdBy = createdBy;
    }

    public UserAccount getCreatedBy() {
        return createdBy;
    }
}
```

The target entity of the association is **`UserAccount`**, a class annotated with `@Entity` and having an `@Id`. `CreatedByUser` itself only provides the reference configuration, not a target entity.

Example UserAccount class:

```java
@Entity
@Table(name = "user_accounts")
public class UserAccount {

    @Id
    private Long id;

    @Column(name = "username", nullable = false)
    private String username;

    protected UserAccount() {}
}
```

### 6.2. Child entity keeping the default FK name

```java
@Entity
@Table(name = "articles")
public class Article extends CreatedByUser {

    @Id
    private Long id;

    private String title;

    protected Article() {}
}
```

The `articles` table can have the column:

```sql
created_by_user_id BIGINT NOT NULL
    REFERENCES user_accounts(id)
```

### 6.3. Child entity changing the join column

The `approval_requests` table follows a convention using an `initiator_id` column. This entity overrides the association:

```java
import jakarta.persistence.AssociationOverride;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "approval_requests")
@AssociationOverride(
    name = "createdBy",
    joinColumns = @JoinColumn(
        name = "initiator_id",
        nullable = false
    )
)
public class ApprovalRequest extends CreatedByUser {

    @Id
    private Long id;

    private String reason;

    protected ApprovalRequest() {}
}
```

Here:

- `name = "createdBy"` is the **inherited property name**, not the SQL name.
- `joinColumns` specifies the FK column of the `approval_requests` table itself.
- The relationship still points to `UserAccount`; only the physical column changes.
- If there are multiple relationships to override, use `@AssociationOverrides` accordingly.

`@AssociationOverride` can be used for supported association mappings, including appropriate join table configurations. It is a tool for adjusting **join metadata**, distinct from `@AttributeOverride` meant for basic/embedded column metadata.

### 6.4. An important note: the superclass does not necessarily contain the ID

`CreatedByUser` has no `@Id`. The two child entities declare their own IDs:

```java
@Entity
public class Article extends CreatedByUser {
    @Id
    private Long id;
}

@Entity
public class ApprovalRequest extends CreatedByUser {
    @Id
    private UUID id;
}
```

This is a completely sound design: **reusing the relationship** without **forcing every entity to use the same ID type and generator**.

## 7. Should `@Id` be placed in a mapped superclass?

### 7.1. When inheriting ID is appropriate

If all child entities follow the same ID policy, you can declare the ID once in the superclass:

```java
@MappedSuperclass
public abstract class NumericIdentified {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id", updatable = false)
    private Long id;

    protected NumericIdentified() {}

    public Long getId() {
        return id;
    }
}
```

Child entities inherit the ID and **do not need to redeclare `@Id`**. With `IDENTITY`, each child table must have an appropriate identity column. Having both `Product(id=1)` and `Customer(id=1)` is completely normal: two different entities, two different tables.

### 7.2. When ID should be left on each child entity

Do not fix `@Id` in the mapped superclass if:

- One entity needs a `Long` identity, another needs a `UUID`.
- One table uses a business key `String code`, another uses a sequence.
- Some entity uses a composite key `@EmbeddedId` or `@IdClass`.
- Some legacy entities have significantly different key names and strategies.
- The data layer differentiates identities per tenant or requires a custom key generation approach.

In this situation, the mapped superclass only holds what is truly shared—such as `createdAt`, `updatedAt`, or creator—while each entity sets its own `@Id`.

Example:

```java
@MappedSuperclass
public abstract class AuditFields {

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    // Getters and callbacks...
}

@Entity
public class Shipment extends AuditFields {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;
}

@Entity
public class ExternalPartner extends AuditFields {
    @Id
    @Column(name = "partner_code")
    private String partnerCode;
}
```

`GenerationType.UUID` was standardized starting in Jakarta Persistence 3.1; projects using older versions must choose a suitable strategy or assign UUIDs manually.

### 7.3. Cannot create a shared generator while ignoring database realities

`@GeneratedValue(strategy = SEQUENCE)` and `@SequenceGenerator` in a mapped superclass can make multiple entities use the same key generation configuration, but the schema does not always allow it or give it the same meaning. For instance, a database might require different sequences per table, or the software might need separate allocation tuning.

`@AttributeOverride` **is not a standard way to override the entire `@GeneratedValue` strategy**. If the generator varies per entity, you may need to keep the ID on each entity, use a documented provider-specific extension, or redesign the base class.

Rule of thumb: **reuse ID configuration when the ID policy is genuinely shared**, do not place ID in the superclass just to save a few lines of annotations.

## 8. Field access, property access, and annotation placement

### 8.1. Choose the same access model

In the `AuditedRecord` example, the `@Id` annotation is placed on the **field**. JPA uses field access for the corresponding mapping, and attributes are managed through fields rather than relying entirely on business getters/setters.

```java
@MappedSuperclass
public abstract class AuditedRecord {

    @Id
    private Long id; // Field access.

    @Column(name = "created_at")
    private Instant createdAt;

    public Long getId() {
        return id;
    }
}
```

If child entities also place annotations on fields, mappings are easy to follow:

```java
@Entity
public class Product extends AuditedRecord {

    @Column(name = "sku")
    private String sku;
}
```

### 8.2. Do not arbitrarily mix field/getter annotations

A confusing example:

```java
@MappedSuperclass
public abstract class Base {

    @Id
    private Long id;
}

@Entity
public class Product extends Base {

    private String name;

    @Column(name = "product_name")
    public String getName() {
        return name;
    }
}
```

If the default access type is field, `@Column` placed on the getter might not be applied as intended. A clearer approach is consistent field mapping, or **`@Access`** to specify the access mode at the appropriate scope when there is a genuine reason.

Explicit configuration example:

```java
@MappedSuperclass
@Access(AccessType.FIELD)
public abstract class Base {
    @Id
    private Long id;
}

@Entity
@Access(AccessType.FIELD)
public class Product extends Base {
    @Column(name = "product_name")
    private String name;
}
```

Property access can be used, but getters/setters and corresponding metadata must be structured properly. **Property names referenced by `@AttributeOverride` or `@AssociationOverride` must follow the Java metadata**, not physical column names.

### 8.3. Which fields of the superclass are persisted?

In a `@MappedSuperclass` using field access, valid persistent inherited fields **do not strictly require `@Column`** to be recognized by JPA. If the provider uses default basic mapping, an unannotated field can still be mapped according to default naming rules.

When you want a field used for computation and not persisted to the database, use `@Transient` or the appropriate Java `transient` modifier:

```java
@MappedSuperclass
public abstract class Base {

    @Transient
    private String cachedDisplayName;

    private transient boolean localDirtyFlag;
}
```

Do not let helper fields in a mapped superclass get unintentionally mapped by JPA just because `@Transient` was forgotten.

## 9. Lifecycle callbacks are inherited, but do not replace transactions

### 9.1. Callbacks in the superclass

`@PrePersist` and `@PreUpdate` can be placed on a mapped superclass to reuse audit logic:

```java
@MappedSuperclass
public abstract class Timestamped {

    @Column(name = "created_at", updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at")
    private Instant updatedAt;

    @PrePersist
    protected void onCreate() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    protected void onUpdate() {
        updatedAt = Instant.now();
    }
}
```

The child entity inherits the mapping and callback logic. When persisting a child entity, the provider handles the lifecycle of the **child entity**, without creating a separate `Timestamped` entity.

### 9.2. Limitations of callbacks

- `@PrePersist` occurs during persist before the corresponding INSERT operation; a database-generated ID may not exist yet when the callback runs.
- `@PreUpdate` is invoked when the provider actually performs a corresponding lifecycle update, not every time a Java setter is called.
- If there are no persistent changes requiring an UPDATE, do not assume the update callback is guaranteed to run.
- JPQL bulk `UPDATE`/`DELETE` bypasses most normal per-managed-entity lifecycle mechanisms, so callbacks do not run automatically as they do when updating entities individually.
- Callbacks do not replace **transactions** or **database constraints**. `NOT NULL` columns and business rules still need proper protection.

If the system receives updates from external SQL, background jobs, and multiple services, `updatedAt` assigned by JPA callbacks **does not automatically reflect updates outside JPA**. Database triggers or synchronization conventions across write channels may be needed.

### 9.3. Should `@EntityListeners` be used?

`@EntityListeners` is another JPA tool for separating lifecycle callbacks into a listener class. If multiple entities only want to reuse **audit behavior** without sharing attributes or mappings, a listener can be clearer than forcing everything to share a superclass.

A mapped superclass is most beneficial when you need to reuse **both field mappings and logic**. Listeners can be combined with suitable entity structures; do not create a parent class full of unused fields just to share one method.

## 10. Inherited `@Version` and concurrent update control

When a mapped superclass contains:

```java
@Version
@Column(name = "row_version")
private long version;
```

each child entity has its own version column. An update to Product checks **the version of the Product row**; an update to Customer checks **the version of the Customer row**—there is no shared "system-wide version" in the superclass.

Example with two transactions:

```text
T1: reads Product #7, version = 3
T2: reads Product #7, version = 3

T1: changes price and commits
    -> UPDATE with WHERE id=7 AND version=3
    -> new version = 4

T2: changes name and commits
    -> UPDATE with WHERE id=7 AND version=3
    -> no row matches old version anymore
    -> optimistic locking exception
```

Placing `@Version` in the mapped superclass is a good choice if **every child entity needs the same optimistic locking mechanism**. However, if a particular entity already uses another control mechanism, putting `@Version` in a shared superclass can introduce unwanted columns/version semantics. Certain collection relationships and bulk operations have different version behaviors; do not treat the annotation as a solution for all concurrency conflicts.

Do not have two `@Version` attributes in the same entity just because both superclass and subclass declare one. If each class needs a separate version, separate the models or choose a consistent policy.

## 11. `@MappedSuperclass` vs. `@Embeddable` and plain Java superclasses

The same set of `createdAt`/`updatedAt` fields can be reused in several ways. The choice should be based on **model semantics**.

### 11.1. `@MappedSuperclass`: reuse via type inheritance

```java
@MappedSuperclass
public abstract class AuditFields {
    @Column(name = "created_at")
    private Instant createdAt;
}

@Entity
public class Product extends AuditFields {
    @Id
    private Long id;
}
```

Fields and methods become an inherited part of the entity. Java only allows extending **one direct superclass**, so choosing a mapped superclass consumes the `extends` slot in object-oriented design.

### 11.2. `@Embeddable`: reuse via composition

```java
@Embeddable
public class AuditInfo {

    @Column(name = "created_at")
    private Instant createdAt;

    @Column(name = "updated_at")
    private Instant updatedAt;
}

@Entity
public class Product {

    @Id
    private Long id;

    @Embedded
    private AuditInfo audit;
}
```

`AuditInfo` is a value object **embedded as a component** of Product, not a superclass. Multiple embeddables can be used in one entity, columns can be adjusted with `@AttributeOverrides`, and they can be accessed via `product.getAudit()` if a getter is defined.

`@Embeddable` fits when the domain wants to say "Product **has an** AuditInfo", rather than "Product **is a** kind of AuditFields". It also avoids coupling to the Java inheritance tree.

If audit logic needs callbacks/automatic timestamps, you must organize callbacks/listeners and embeddable updates appropriately; do not assume all callback mechanisms in a mapped superclass work identically inside an embeddable.

### 11.3. Java superclass without `@MappedSuperclass`

```java
public abstract class PlainBase {
    private Instant createdAt;

    public Instant getCreatedAt() {
        return createdAt;
    }
}

@Entity
public class Product extends PlainBase {

    @Id
    private Long id;
}
```

Java still inherits fields/methods, but a superclass **not marked as a mapped superclass or entity** is not a source of inherited JPA mapping in the way `@MappedSuperclass` provides. Do not expect fields in a plain Java class to automatically be persisted in child tables.

If you want to persist `createdAt`, the clear way is to declare the mapping properly in the entity, use `@Embeddable`, or place `@MappedSuperclass` on the base class if the inheritance model fits.

### 11.4. Comparison

| Criterion | `@MappedSuperclass` | `@Embeddable` | Plain Java superclass |
|---|---|---|---|
| Java relationship | `extends Base` | `has-a` component | `extends Base` |
| Persistent metadata reused? | Yes | Yes, when `@Embedded` | Not via the mapped superclass mechanism |
| Has its own entity/table? | No | No | No |
| Can contain inherited `@Id`? | Yes | Not used as an entity root `@Id` in the same way | No |
| Directly queryable as an entity? | No | No | No |
| Suitable when | Multiple entities share fields/ID/audit/callbacks | Multiple entities share a value object | Only reusing Java methods/logic is needed |
| Consumes Java `extends` slot? | Yes | No | Yes |

Both mapped superclasses and embeddables may require `@AttributeOverride` when column names differ; the attribute path in the override depends on the nesting structure.

## 12. Mapped superclasses in a multi-level hierarchy

An entity can inherit through multiple levels, where mapped superclasses at multiple tiers provide metadata:

```text
@MappedSuperclass Identified
    @Id Long id
           |
           v
@MappedSuperclass Audited
    Instant createdAt
    Instant updatedAt
           |
           v
@Entity Product
    String sku
    BigDecimal price
```

Example:

```java
@MappedSuperclass
public abstract class Identified {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    public Long getId() {
        return id;
    }
}

@MappedSuperclass
public abstract class Audited extends Identified {

    @Column(name = "created_at")
    private Instant createdAt;
}

@Entity
public class Product extends Audited {

    @Column(name = "sku")
    private String sku;
}
```

`Product` inherits ID from `Identified` and `createdAt` from `Audited`. JPA does not need `identified` or `audited` tables. Inherited mappings are merged in the concrete entity.

However, the deeper the inheritance hierarchy, the harder it becomes to trace the origin of `@Id`, `@Column`, callbacks, and access types. If a superclass starts containing many fields unused by some subclasses, that is a sign to split into narrower mapping blocks or use composition.

### Do not declare duplicate IDs in the child entity

An undesirable example:

```java
@MappedSuperclass
abstract class Identified {
    @Id
    private Long id;
}

@Entity
class Product extends Identified {

    @Id
    private Long productId; // Creates another identifier.
}
```

This turns the model away from the intended single-key entity, potentially causing metadata errors or unintended composite key requirements. If entities have different ID policies, **do not put `@Id` in the shared superclass**.

## 13. Inheriting `equals`/`hashCode` methods: points requiring caution

`@MappedSuperclass` can share Java methods, but placing `equals` and `hashCode` using ID in the parent class **does not automatically fit every child entity**.

### 13.1. Two different entity types can have the same ID

Because `Product` and `Customer` have separate tables:

```text
products.id = 1
customers.id = 1
```

If the base class implements:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof AuditedRecord that)) {
        return false;
    }
    return Objects.equals(getId(), that.getId());
}
```

then `Product(id=1)` and `Customer(id=1)` could be considered equal even though they are **two independent entity types**. Moreover, two new entities both with `id == null` could also be treated as equal if the code does not check for non-null IDs.

How to think when identity-based equality is needed:

- Two identical Java references are always equal.
- Two distinct entity references should only compare equal based on an **assigned ID** and **entity types with the same identity meaning**.
- When Hibernate proxies or entity inheritance are present, you must define what "same type" means in a provider-compatible way.
- `hashCode` must remain stable if an entity is placed into a `HashSet` before its ID is generated; using `Objects.hashCode(id)` can change its bucket after persist.

Do not put a "one size fits all" `equals`/`hashCode` into a mapped superclass if it fails to consider entity type, proxies, transient IDs, and tenant scope. When there is no need to compare entities across multiple persistence contexts, default reference equality can also be a simple choice.

### 13.2. Audit fields are not identifiers

Two Products with the same `createdAt` and `updatedAt` are still two different Products. Timestamps, version, or creator are not identity keys.

Do not implement equality based on all audit and mutable business fields. These attributes can change and make the entity's hash fluctuate, leading to collection bugs or triggering lazy loading during comparison.

## 14. Inherited relationships do not mean a polymorphic target

A practical question: "If Product and Customer both extend AuditedRecord, can we create an `ActivityLog` entity with `@ManyToOne AuditedRecord target`?"

An example incompatible with standard mapping:

```java
@Entity
public class ActivityLog {

    @Id
    private Long id;

    @ManyToOne
    private AuditedRecord target; // AuditedRecord is not an entity.
}
```

Reason: a JPA association like `@ManyToOne` must point to a valid **entity type**. `AuditedRecord` is only a mapped superclass, with no entity identity/root table for the provider to use as a generic polymorphic target.

Design options:

1. **If Product and Customer are genuinely subtypes of the same entity concept**, switch the model to an entity root with appropriate `@Inheritance`.
2. **If they are independent entities**, ActivityLog can store `targetType` + `targetId` as two scalar attributes, though this is an application-interpreted polymorphic reference without a normal SQL FK protecting against multiple different tables. Integrity and lookup must be explicitly designed.
3. Use **two separate associations** if there are only a few target types and strong database constraints are needed.
4. Use an event table/snapshot or another aggregate root if auditing does not need direct ORM association access to the target entity.

Do not expect `targetEntity=AuditedRecord.class` to turn a mapped superclass into an entity. The `targetEntity` attribute does not change the metadata nature of the target class.

## 15. Schema design and migrations when adding a field to the superclass

A small change in a mapped superclass can impact **multiple physical tables**.

Suppose `AuditedRecord` initially has only:

```java
@Column(name = "created_at")
private Instant createdAt;
```

Later you add:

```java
@Column(name = "updated_by", length = 120)
private String updatedBy;
```

Since `Product` and `Customer` both inherit from it, the new mapping requires an `updated_by` column in **both tables**, unless overridden or designed otherwise.

The migration might include:

```sql
ALTER TABLE products
ADD COLUMN updated_by VARCHAR(120);

ALTER TABLE customers
ADD COLUMN updated_by VARCHAR(120);
```

If one table is forgotten, reads/writes on the corresponding child entity may fail with a missing column error.

### 15.1. Cases prone to schema drift

- Changing `@Column(name="created_at")` to `created_on` in the superclass but only migrating one table.
- Changing `nullable=true` to `false` without backfilling old data in all tables.
- Adding `@Version` in the superclass while forgetting to create/backfill version for one child entity.
- Changing the ID strategy from `IDENTITY` to `SEQUENCE` without synchronizing the database generators of the tables.
- Changing an enum or shared column type while some legacy entities use a different representation.
- Renaming a Java field, causing default column names to change across multiple tables due to missing explicit `@Column`.

**Shared metadata reduces code duplication, but can increase the number of tables needing migration whenever conventions change.** This is an important trade-off of `@MappedSuperclass`.

### 15.2. Should hbm2ddl auto-generation be used for all columns?

JPA providers like Hibernate can assist with schema generation/validation in development environments, but you should not rely on automatic DDL modification to migrate production without control. Use migrations like Flyway or Liquibase following a proper deployment workflow and verify the schema of **every child entity**.

When upgrading the provider, check naming rules, type bindings, sequence allocation, and generated DDL because inherited mappings still depend on the dialect.

## 16. Performance and query design

### 16.1. `@MappedSuperclass` itself does not generate JOINs

Because there is no separate base table, when reading Product, the ORM usually accesses the `products` table and needed associations. `@MappedSuperclass` **does not require a JOIN to a superclass table**.

For `Product extends AuditedRecord`:

```jpql
select p
from Product p
where p.createdAt >= :from
```

`p.createdAt` is a valid inherited property on the `Product` entity. The provider maps it to the `products.created_at` column or its overridden name.

However, you cannot use:

```jpql
-- Invalid if AuditedRecord is only @MappedSuperclass:
select a from AuditedRecord a
```

To fetch both Product and Customer with the same creation time, you can run two corresponding queries or organize a dedicated read model. If polymorphic queries are frequently required, that is a sign to revisit the entity inheritance model.

### 16.2. Inherited relationships can carry fetch costs

If a mapped superclass declares:

```java
@ManyToOne(fetch = FetchType.EAGER)
private UserAccount owner;
```

then **every child entity inheriting this association** may incur the fetch cost without using `owner` in the active use case. Usually you should proactively select fetch plans based on need; `LAZY` on `@ManyToOne` can be useful, though you must understand proxies and session/transaction boundaries.

Do not put a large `@OneToMany` collection into a superclass just because a few entities have a similarly named relationship if their business logic and database structures are not truly identical. A mapped superclass reuses metadata, and can thus accidentally **multiply fetch/dirty-checking costs** across many entities.

### 16.3. Shared design packages should be small and stable

A good mapped superclass usually only shares components that are **truly consistent**:

- Shared ID strategy when there is evidence multiple entities use the same one.
- Timestamps or audit fields with identical semantics.
- Version field when all child entities use optimistic locking together.
- Associations that are genuinely identical in target, lifecycle, and join semantics.

If the number of `@AttributeOverride`, `@AssociationOverride`, and business exceptions grows, the shared component is becoming too broad. You can split into mapped superclasses by entity group or move some fields into `@Embeddable` instead of building deep inheritance trees.

## 17. Common mistakes

| Situation | Why it is wrong / error-prone | How to handle |
|---|---|---|
| Putting `@Entity` on base just to share columns | Accidentally creates an entity hierarchy with different polymorphism/schema semantics | Use `@MappedSuperclass` if the base is not an entity |
| Expecting JPQL `from Base` to work with mapped superclass | Base is not an entity name/type | Query child entities, or use an entity root when polymorphism is needed |
| Using `@ManyToOne Base` as association target | Mapped superclass has no entity identity | Point to a real entity type or redesign the hierarchy |
| Forgetting `@MappedSuperclass` on a class holding `@Column` to be inherited | Plain Java superclasses do not provide mapped inheritance metadata this way | Annotate `@MappedSuperclass` or use embeddable/separate fields |
| Declaring `@Id` in base and adding another `@Id` in child | Can create unintended composite key config/invalid metadata | Only place ID where it reflects the true policy |
| Child entities need different generators | Shared `@GeneratedValue` causes schema/strategy conflicts | Keep ID on individual entities or split bases |
| Using `@AttributeOverride` to change a relationship | AttributeOverride is for basic/embedded attribute columns | Use `@AssociationOverride` when changing join metadata |
| Using SQL column name instead of Java name in override | JPA matches by inherited property name | Use `createdAt`, not `created_at` |
| Changing a column in base but migrating only one table | Inherited mapping applies to multiple tables | Migrate all child tables needing the new column |
| Mixing field/getter mappings inconsistently | Annotations may be ignored or cause metadata errors | Standardize access type, use `@Access` when needed |
| Base `equals` using only non-null ID while ignoring concrete type | Product #1 and Customer #1 may be treated as the same object | Define identity by entity type and appropriate ID |
| Using `hashCode` that changes with generated ID | HashSet/HashMap may fail to locate elements | Choose a stable hash policy or immutable key |
| Assuming `@PreUpdate` always runs when changing a Java field | Not every setter triggers a SQL UPDATE | Understand dirty checking, flush, and lifecycle |
| Expecting bulk JPQL update to run all callbacks | Bulk queries bypass per-entity lifecycle callbacks | Handle audit/state in service or DB by design |
| Using `@MappedSuperclass` when a shared parent table is needed | Mapped superclass does not create a parent table | Choose `@Entity` inheritance such as `JOINED` or `SINGLE_TABLE` |
| Using one giant base for all entities | Every entity must carry unsuitable fields/mappings | Split mappings by semantics, consider embeddables |

### 17.1. Error example: expecting the provider to create a base table

```java
@MappedSuperclass
@Table(name = "base_records")
public abstract class BaseRecord {

    @Id
    private Long id;
}
```

`@MappedSuperclass` is not an entity and does not create a table just because `@Table` is present. Do not put `@Table` as a request to create a parent table; if you want a parent entity with a table, you must choose proper entity inheritance.

### 17.2. Error example: overriding with the wrong attribute name

```java
@MappedSuperclass
public abstract class Audited {

    @Column(name = "created_at")
    private Instant createdAt;
}

@Entity
@AttributeOverride(
    name = "created_at", // Wrong: this is the SQL column name.
    column = @Column(name = "inserted_at")
)
public class Product extends Audited {
}
```

Correct way:

```java
@AttributeOverride(
    name = "createdAt",  // Correct: the Java attribute name.
    column = @Column(name = "inserted_at")
)
```

The field name in `@AttributeOverride` must match the JPA mapping attribute, not just the DDL.

## 18. Choosing a solution by scenario

| Requirement | Starting design | Reason |
|---|---|---|
| Multiple distinct entities all have createdAt/updatedAt | Compact audit mapped superclass | Avoids repeating metadata and callbacks |
| All child entities use the same `Long id`, same generator | Mapped superclass declaring `@Id` | Consistent shared ID mapping |
| Child entities have different ID types/generators | Audit mapped superclass **without `@Id`** | Keeps flexibility in each entity |
| Shared multi-field value object like `Money` or `Address` | `@Embeddable` | Has-a relationship, does not consume `extends` |
| Multiple subtypes belong to one entity type and need shared queries | `@Entity` root + `@Inheritance` | Needs polymorphic entity identity |
| Only need to share validation methods, no persistence mapping | Plain Java superclass or service/helper | No JPA annotations needed |
| Child entity needs a different column name for inherited field | `@AttributeOverride` | Keeps shared Java property, changes column mapping |
| Child entity needs a different FK name for inherited association | `@AssociationOverride` | Adjusts specific join metadata |
| Tables have overly different structures | Do not force the same base mapping | Reduces overrides, reduces schema coupling |
| Multiple systems update audit timestamps outside JPA | Consider DB triggers or audit infrastructure | JPA callbacks do not observe all write paths |

A useful design principle: **"Use a mapped superclass to share what multiple entities *have* in common at the storage layer, not to declare that they *are the same entity type*."**

## 19. Practice

### Exercise 1 — Reusing audit and version

Create `AuditedRecord` containing `id`, `version`, `createdAt`, and `updatedAt` as in Section 3. Create `Product` and `Customer` extending it, each with different business fields.

Write the schema for both tables and create a few records. Determine:

1. Is there an `audited_records` table?
2. Which tables contain the inherited columns?
3. Can both child entities have `id = 1`?
4. Is JPQL `select p from Product p where p.createdAt > :time` valid?
5. Why is `select a from AuditedRecord a` different?

### Exercise 2 — Overriding an inherited column name

Suppose the legacy `customers` table uses `registered_at`. Add:

```java
@AttributeOverride(
    name = "createdAt",
    column = @Column(
        name = "registered_at",
        nullable = false,
        updatable = false
    )
)
```

to `Customer`. Compare the SQL schema before and after, explain why Product's column does not change and `getCreatedAt()` still works.

### Exercise 3 — Overriding an association

Write a `CreatedByUser` mapped superclass with `@ManyToOne UserAccount createdBy` and default join column `created_by_user_id`. Create `Article` and `ApprovalRequest`, where ApprovalRequest uses `@AssociationOverride` to switch the FK to `initiator_id`.

Examine how the two tables differ in FK names. Answer for yourself: is `CreatedByUser` the target entity of the relation?

### Exercise 4 — Two different ID types

Create `Shipment` using `UUID` and `LegacyPartner` using `String partnerCode`. Both need audit timestamps.

Try designing a common superclass with `Long id` and explain why it does not fit. Then create `AuditFields` **without declaring an ID**, letting each entity map its key according to its needs.

### Exercise 5 — Optimistic locking

Create a Product at version 1. Open two separate `EntityManager`s/transactions, both loading that Product. The first transaction changes the price and commits, the second changes the name and commits.

Observe the optimistic locking exception and explain whether the `row_version` column resides in the `products` table or an imaginary superclass table.

### Exercise 6 — Mapped superclass or entity hierarchy?

Consider three classes `CreditCardPayment`, `BankTransferPayment`, and `CashPayment`. The business needs to query all Payments via one API, store references to Payment from Refund, and build aggregate reports.

Explain why `@Entity Payment` with `@Inheritance` may be more appropriate than `@MappedSuperclass Payment`. Then compare with `Customer` and `Product`, which only share audit timestamps without sharing entity identity.

### Exercise 7 — Migration when adding a field to the base

Add `updatedBy` to `AuditedRecord`. Suppose the system has four inheriting entities with four separate tables. List the migrations needed and the risks if the column is added to only one table.

### Exercise 8 — Diagnosing access type and transient fields

A base has `@Id` on the field, while a child entity puts `@Column` on the getter. Choose a consistent access strategy and adjust the annotations accordingly.

Add a cache field `String displayCache` to the superclass. Ensure it is not persisted to the database using `@Transient` or Java `transient`, and explain why.

## 20. Key takeaways

**`@MappedSuperclass` is used to reuse persistence mappings and behavior via Java inheritance, yet the superclass itself is not a JPA entity.** Inherited fields such as `@Column`, `@Id`, `@Version`, and associations are mapped into **each child entity's table**, not into a separate superclass table.

When schema differences exist, use **`@AttributeOverride`** to adjust basic/embedded column mappings and **`@AssociationOverride`** to adjust join metadata of inherited associations. Keep field/property access, ID generation strategy, and migration policies consistent, since a change in the superclass can impact multiple tables.

Finally, do not use `@MappedSuperclass` instead of **`@Entity` inheritance** when polymorphic queries or associations to the parent entity are needed. Nor should you force a superclass containing a shared ID when child entities have different identification schemes. Good design shares only genuinely stable attributes, letting each entity retain **its own identity and business lifecycle**.
