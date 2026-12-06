# Natural Keys with `@NaturalId` and Querying by Business Key in Hibernate

## 1. What Is a Natural Key?

In relational data applications, a **natural key** (or *natural identifier*) is one or more attributes that carry business meaning and uniquely identify a record within a defined scope. Examples include a product `sku`, a country's ISO code, or the pair `tenantId` and `externalCode` for an object synchronized from another system.

A natural key differs from a **primary key** commonly used in ORM. The primary key is the durable identifier of a database row; it can be a database-generated number with no business meaning.

Suppose we have a product table:

| id | sku | title |
|---:|---|---|
| 101 | SKU-001 | Mechanical Keyboard |
| 102 | SKU-002 | Wireless Mouse |
| 103 | SKU-003 | 27-inch Monitor |

Here:

- `id` is the primary key Hibernate uses to identify the entity in the persistence context.
- `sku` is the business key used by warehouse staff, users, or APIs to locate a product.
- `title` is a descriptive attribute; neither stable nor unique enough to identify a product.

Hibernate provides **`org.hibernate.annotations.NaturalId`** to declare that a property (or group of properties) forms an entity's natural identifier. This declaration enables natural-key lookup APIs such as `Session.bySimpleNaturalId(...)` and `Session.byNaturalId(...)`; additionally, Hibernate manages mappings from natural ID to primary key and can cache that mapping if configured appropriately.

```mermaid
flowchart LR
    A["Request: find SKU-001"]
    B["Natural ID: sku=SKU-001"]
    C["Primary key: id=101"]
    D["Product Entity #101"]

    A --> B
    B --> C
    C --> D
```

**Important rule:** `@NaturalId` adds a business-level way to identify entities; it **does not replace `@Id`** and does not make a SKU value a valid argument for `EntityManager.find(Product.class, ...)` when the entity's primary key is `Long id`.

## 2. Distinguishing `@Id`, `@NaturalId`, and `UNIQUE` Constraints

| Concept | Primary Role | Standard Jakarta Persistence? | Behavior with Hibernate |
|---|---|---|---|
| `@Id` | Declares the entity's primary key. | Yes | Used by `EntityManager.find`, `Session.get`/`find`, and the identity map. |
| `@GeneratedValue` | Describes how the primary key value is generated. | Yes | Supports identity, sequence, and other strategies. |
| `@NaturalId` | Marks an attribute belonging to the natural key. | **No**; a Hibernate extension. | Enables natural-ID loading APIs and natural-ID mapping resolution. |
| `@Column(unique = true)` | Hints a unique constraint for a single column during schema generation. | Yes | Does not provide the `byNaturalId` API by itself. |
| `@Table(uniqueConstraints = ...)` | Declares table-level unique constraints, including composite ones. | Yes | Does not provide the `byNaturalId` API by itself. |
| Database `UNIQUE` | Enforces uniqueness when writing data. | Belongs to the database | Final line of defense against concurrent transactions or multiple writers. |

Example of an entity where `@Id` and `@NaturalId` coexist:

```java
@Entity
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NaturalId
    @Column(nullable = false, updatable = false)
    private String sku;

    // ...
}
```

A row is still identified internally by Hibernate primarily through `id`. Yet the application can look up by `sku` without knowing `id` upfront.

**Do not rely solely on annotations to guarantee uniqueness in production.** When Hibernate generates DDL, `@NaturalId` may contribute a unique constraint; however, real schemas are often created via Flyway, Liquibase, or custom scripts. Always verify and declare `UNIQUE` constraints in the database matching your exact business scope.

## 3. When Should an Attribute Be Chosen as a Natural ID?

A good business key typically has these traits:

1. **Clear uniqueness:** no two records share the same value within the defined scope.
2. **Business significance:** codes used by APIs, users, or external systems to look up objects.
3. **Stability:** rarely changes, ideally immutable after entity creation.
4. **Availability:** the application already knows the value when looking up, without an expensive construction process.
5. **Consistent comparison rules:** clear definition of letter casing, whitespace, Unicode, prefixes, formatting, and tenant scope.

Common examples:

| Data Type | Natural ID Candidate | Notes |
|---|---|---|
| Inventory product | `sku` | SKU fits only if business rules guarantee uniqueness and sufficient stability. |
| Country | `isoCode` | Confirm coding standard and how code revisions are handled. |
| Account code within an organization | `organizationId + accountCode` | Codes can collide across organizations; requires a composite key. |
| Document from a partner | `partnerId + externalDocumentId` | Unique within partner scope; validate external input data. |
| User | `email` or `username` | Often **mutable**, requiring evaluation of `mutable = true` and identity policy. |
| Order | `orderNumber` | Suitable only when the system guarantees order numbers are never reused. |

An email address is not automatically a good natural ID: users can change emails, multiple accounts may share an email depending on domain rules, or email normalization rules may evolve. If a business identifier is unstable, sticking with a surrogate primary key and querying via JPQL/Criteria or regular unique indexes can be simpler.

### 3.1. Uniqueness Scope Matters More Than Attribute Name

Suppose code `CUS-001` can exist in two tenants:

```text
Tenant A: customerCode = CUS-001
Tenant B: customerCode = CUS-001
```

Then `customerCode` **is not** a global natural ID. The true key might be `(tenantId, customerCode)`. Marking only `customerCode` with `@NaturalId` misrepresents the model's identity rules to Hibernate.

## 4. Complete Example: Single Natural Key with `@NaturalId`

Let us build a `Product` entity using `id` as the primary key and `sku` as the natural ID. Examples use Jakarta Persistence and Hibernate ORM 6.x with Java 17.

### 4.1. Defining the Entity

```java
package com.example.catalog;

import java.util.Locale;
import java.util.Objects;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import org.hibernate.annotations.NaturalId;

@Entity
@Table(name = "catalog_product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NaturalId
    @Column(
        name = "sku",
        nullable = false,
        updatable = false,
        length = 64
    )
    private String sku;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    protected Product() {
        // JPA requires a no-arg constructor.
    }

    public Product(String sku, String title) {
        this.sku = normalizeSku(sku);
        this.title = Objects.requireNonNull(title);
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String newTitle) {
        this.title = Objects.requireNonNull(newTitle);
    }

    public static String normalizeSku(String raw) {
        String normalized = Objects
            .requireNonNull(raw, "sku")
            .trim()
            .toUpperCase(Locale.ROOT);

        // Illustrative rule: SKU uses a restricted ASCII character set.
        if (!normalized.matches("[A-Z0-9_-]{3,64}")) {
            throw new IllegalArgumentException(
                "SKU must contain 3-64 characters: A-Z, 0-9, _ or -"
            );
        }
        return normalized;
    }
}
```

Explanation:

- `@Id` and `@GeneratedValue` create a primary key independent of SKU naming rules.
- `@NaturalId` informs Hibernate that `sku` is the natural key.
- By default `@NaturalId` is **immutable** (`mutable = false`); `@Column(updatable = false)` reinforces this intent in column mapping, and the entity provides no setter to alter SKU.
- `normalizeSku` standardizes how SKUs are stored and queried within this example domain.
- `title` is mutable data; it does not participate in the natural key.

Normalization policies must fit actual business codes. Do not mechanically apply `toUpperCase` to identifiers where letter casing is meaningful, such as certain external tokens or case-sensitive codes.

### 4.2. Database Constraints

Illustrative SQL schema:

```sql
CREATE TABLE catalog_product (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    title VARCHAR(200) NOT NULL,
    CONSTRAINT uk_catalog_product_sku UNIQUE (sku)
);
```

Identity syntax varies across H2, PostgreSQL, MySQL, and other databases. When creating real schemas, use syntax and migrations compatible with your target database.

**Why is `UNIQUE` still needed?** If two transactions concurrently check "SKU does not exist yet" and both `persist` a product with the same SKU, Java checks cannot guarantee uniqueness. The database constraint blocks at least one competing write. `@NaturalId` helps Hibernate identify and query; the database constraint protects data integrity.

### 4.3. Persisting a Product

Java SE application example using `RESOURCE_LOCAL` transactions, with `SessionFactory` initialized from the persistence unit:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public void insertProduct(
        SessionFactory sessionFactory,
        String sku,
        String title) {

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        try {
            Product product = new Product(sku, title);
            session.persist(product);
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

Each `Session` has its own persistence context; the transaction commits or rolls back; the session closes via `try-with-resources`. In Spring or Jakarta EE applications, transactions and sessions are typically managed by the framework/container, in which case you should not manually write this Java SE lifecycle boilerplate.

## 5. Querying a Single Natural Key with `bySimpleNaturalId`

Hibernate provides `Session.bySimpleNaturalId(EntityClass.class)` when the natural ID consists of **a single property**.

```java
try (Session session = sessionFactory.openSession()) {
    Product product = session
        .bySimpleNaturalId(Product.class)
        .load("SKU-001");

    if (product == null) {
        System.out.println("Product not found");
    } else {
        System.out.println(product.getTitle());
    }
}
```

`load("SKU-001")` returns the managed entity in the current session if found, or `null` if no matching record exists.

You can visualize this call as the following conceptual sequence:

```mermaid
sequenceDiagram
    participant App as Application
    participant Session as Hibernate Session
    participant Cache as Natural-id resolution/cache
    participant DB as Database

    App->>Session: bySimpleNaturalId(Product.class).load("SKU-001")
    Session->>Cache: Look up SKU -> primary key mapping
    alt Sufficient data in context/cache
        Cache-->>Session: Primary key / entity resolution
    else No matching mapping yet
        Session->>DB: Query Product by sku
        DB-->>Session: Data / primary key
    end
    Session-->>App: Managed Product or null
```

This diagram illustrates the conceptual flow. Actual SQL counts depend on the persistence context, natural-ID cache, entity cache, dialect, and Hibernate settings; never assume this call always emits exactly one SQL query or zero SQL queries.

### 5.1. Do Not Use `EntityManager.find` with a Natural ID

If the primary key is `Long id`:

```java
Product byId = em.find(Product.class, 101L); // Correct: by @Id.

// Incorrect for this model:
// Product invalid = em.find(Product.class, "SKU-001");
```

Jakarta Persistence's `find` method accepts the **primary key value**, not an arbitrary attribute marked `UNIQUE` or `@NaturalId`.

### 5.2. `byNaturalId` Also Queries Single Keys

When using Hibernate's general API:

```java
Product product = session
    .byNaturalId(Product.class)
    .using("sku", "SKU-001")
    .load();
```

`"sku"` is the **Java property name mapped by Hibernate**, not an SQL alias or arbitrary column name. In the example above, field and column names match, whereas in a mapping like `@Column(name = "external_sku") private String sku;`, `using` still passes `"sku"`.

For a single natural ID, `bySimpleNaturalId` is usually more concise; for a multi-property natural ID, use `byNaturalId`.

### 5.3. `getReference` Differs from `load`

The natural-ID loader also offers `getReference(...)`, analogous in spirit to JPA's `getReference`: its goal is returning an entity reference, potentially via a proxy or lazy resolution when conditions permit.

```java
Product reference = session
    .bySimpleNaturalId(Product.class)
    .getReference("SKU-001");
```

Do not assume `getReference` definitively checks existence at call time, or definitely avoids querying the database. Hibernate may need to resolve the natural ID to a primary key before constructing the reference; subsequent operations may trigger queries or throw an exception if the record does not exist.

If business logic needs "find product, and return 404/empty if missing", `load(...)` expresses that intent more clearly.

## 6. Composite Natural IDs from Multiple Attributes

Suppose a multi-tenant system receives product codes from multiple stores; the same code `P-100` can exist across tenants. The business key is:

```text
(tenantId, externalCode)
```

Annotate **`@NaturalId` on both fields** so they jointly form a composite natural ID:

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import org.hibernate.annotations.NaturalId;

@Entity
@Table(
    name = "inventory_item",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_inventory_tenant_code",
        columnNames = {"tenant_id", "external_code"}
    )
)
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NaturalId
    @Column(
        name = "tenant_id",
        nullable = false,
        updatable = false
    )
    private Long tenantId;

    @NaturalId
    @Column(
        name = "external_code",
        nullable = false,
        updatable = false,
        length = 80
    )
    private String externalCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected InventoryItem() {
    }

    public InventoryItem(
            Long tenantId,
            String externalCode,
            int quantity) {

        this.tenantId = tenantId;
        this.externalCode = externalCode;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getExternalCode() {
        return externalCode;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

Lookup:

```java
InventoryItem item = session
    .byNaturalId(InventoryItem.class)
    .using("tenantId", tenantId)
    .using("externalCode", externalCode)
    .load();
```

Both attributes must be supplied for Hibernate to resolve the complete natural ID. Do not use `bySimpleNaturalId` because the entity has **multiple natural-ID properties**.

Conceptually:

```text
Tenant A + P-100  -> InventoryItem #17
Tenant B + P-100  -> InventoryItem #82
Tenant A + P-200  -> InventoryItem #93
```

Looking up `P-100` without knowing the tenant could yield multiple results. Tenant scope must be enforced at every read/write point, including APIs, validation, and database constraints.

**Note:** composite unique constraints must align with nullability and soft-delete semantics. For example, many databases allow multiple rows with `NULL` in a column participating in a unique constraint; mark columns `NOT NULL` when the natural ID is mandatory. If a code only needs to be unique among active records, align filtered/conditional unique indexes and code-reuse policies with the database.

## 7. Querying Business Keys with JPQL/JPA

`@NaturalId` is a **Hibernate-specific** API. When you want repositories to use standard Jakarta Persistence APIs or the application has not committed to natural-ID mappings, you can still query a business property using JPQL:

```java
import java.util.Optional;

import jakarta.persistence.EntityManager;
import jakarta.persistence.NoResultException;

public Optional<Product> findBySkuJpa(
        EntityManager em,
        String rawSku) {

    String sku = Product.normalizeSku(rawSku);

    try {
        Product product = em.createQuery(
                """
                select p
                from Product p
                where p.sku = :sku
                """,
                Product.class
            )
            .setParameter("sku", sku)
            .getSingleResult();

        return Optional.of(product);
    } catch (NoResultException ex) {
        return Optional.empty();
    }
}
```

JPQL uses **entity names and Java property names**, not SQL table names. If two rows share the same SKU due to corrupted data or a missing uniqueness constraint, `getSingleResult()` throws `NonUniqueResultException`; here we intentionally avoid turning a data-integrity error into "just pick one row".

The same `Product` entity can support **both** lookup styles:

| Requirement | Example | Portability |
|---|---|---|
| Find by primary key | `em.find(Product.class, id)` | Standard Jakarta Persistence |
| Find by business attribute | JPQL with `where p.sku = :sku` | Standard Jakarta Persistence |
| Find by single natural ID | `session.bySimpleNaturalId(Product.class).load(sku)` | Hibernate-specific |
| Find by composite natural ID | `session.byNaturalId(...).using(...).load()` | Hibernate-specific |

JPQL queries work completely normally on a `UNIQUE` column **without `@NaturalId`**. The benefit of `@NaturalId` lies in declaring the business identity model to Hibernate and leveraging Hibernate's natural-ID lookup/caching mechanisms, rather than enabling queries on unique columns in general.

## 8. Using `@NaturalId` Through `EntityManager` in JPA Applications

If business code receives an `EntityManager` backed by Hibernate, use `unwrap` when needing the natural ID API:

```java
import jakarta.persistence.EntityManager;
import org.hibernate.Session;

public Product loadWithNaturalId(
        EntityManager em,
        String rawSku) {

    Session session = em.unwrap(Session.class);

    return session
        .bySimpleNaturalId(Product.class)
        .load(Product.normalizeSku(rawSku));
}
```

`em.unwrap(Session.class)` accesses the Hibernate API of the underlying session. **Do not open a second session** when the current EntityManager already belongs to the business transaction/persistence context.

In a Spring environment:

```java
import java.util.Optional;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.hibernate.Session;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class ProductLookupRepository {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public Optional<Product> findBySku(String rawSku) {
        Session session = em.unwrap(Session.class);

        Product product = session
            .bySimpleNaturalId(Product.class)
            .load(Product.normalizeSku(rawSku));

        return Optional.ofNullable(product);
    }
}
```

In this example, Spring manages the transaction and entity manager; do not call `close()` on an instance injected via `@PersistenceContext`. `@Transactional(readOnly = true)` is an optimization/intent hint to the transaction manager, **not an absolute guard against writes**.

Using `unwrap` couples that repository method to Hibernate. If provider portability is required later, JPQL or Criteria API can be used for that lookup method instead.

## 9. Immutable vs. Mutable Natural IDs

The `@NaturalId` annotation supports the `mutable` attribute:

```java
@NaturalId // Equivalent to @NaturalId(mutable = false).
private String sku;
```

By default, natural keys are treated as **immutable**. That is usually the better choice, because changing business identifiers easily breaks consistency across URLs, caches, external systems, and related records.

### 9.1. Why Prefer Immutable Natural Keys?

Suppose an SKU is printed on product labels, passed through APIs, and used to reconcile warehouse and e-commerce systems. If SKUs change repeatedly:

- Records synced to external systems may continue referencing the old code.
- URLs or messages storing the SKU can become invalid.
- Application cache keys must be updated or invalidated.
- Users may confuse old and new products during lookups.
- Policies must decide whether old codes can be recycled.

If the domain has a stable identifier, avoid providing a setter on the natural ID. With `mutable = false`, Hibernate expects the value not to change after the entity is persisted; attempting to update an immutable natural ID may be detected and rejected during flush.

`@Column(updatable = false)` primarily affects how Hibernate builds `UPDATE` statements, while `@NaturalId(mutable = false)` expresses immutability at the natural-ID model level. Do not rely on one annotation or layer as the sole defense against mutations outside the ORM; design appropriate APIs and data constraints.

### 9.2. When Business Requirements Allow a Natural ID to Change

For example, a login name that can be changed:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import org.hibernate.annotations.NaturalId;

@Entity
public class UserAccount {

    @Id
    private Long id;

    @NaturalId(mutable = true)
    @Column(name = "login_name", nullable = false, length = 80)
    private String loginName;

    @Version
    private Long version;

    protected UserAccount() {
    }

    public String getLoginName() {
        return loginName;
    }

    public void renameLogin(String newName) {
        this.loginName = newName;
    }
}
```

Updating inside a transaction:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        UserAccount account = session
            .bySimpleNaturalId(UserAccount.class)
            .load("OLD_LOGIN");

        if (account == null) {
            throw new IllegalArgumentException(
                "Account does not exist"
            );
        }

        account.renameLogin("NEW_LOGIN");

        // Hibernate synchronizes natural-ID mapping in the context
        // and updates the DB on flush/commit per the configured policy.
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

When a natural ID is mutable, Hibernate must keep natural-ID mappings synchronized with the current state of managed entities. By default, when loading by a mutable natural ID, Hibernate may inspect unflushed changes in the persistence context to resolve values accurately.

An option exists:

```java
UserAccount account = session
    .bySimpleNaturalId(UserAccount.class)
    .setSynchronizationEnabled(false)
    .load("NEW_LOGIN");
```

**Use this only when certain there are no unsynchronized natural-ID changes in the session.** Disabling synchronization can prevent lookups from reflecting natural-ID values modified earlier in the persistence context. It is a situational optimization, not a default to enable on every repository.

### 9.3. What Problem Does `@Version` Solve?

`@Version` lets Hibernate use **optimistic locking** to detect certain concurrent updates to the same record. It is useful when two transactions simultaneously edit the user or the natural ID.

However, `@Version` does not replace a `UNIQUE` constraint. If two transactions attempt to create **two new records** with the same `loginName`, they do not share an existing versioned row to conflict on; the database unique constraint itself must block duplicate business keys.

## 10. Natural-ID Cache: Mapping Business Keys to Primary Keys

One reason to use `@NaturalId` is that Hibernate can manage **natural-ID resolution**, i.e., the mapping:

```text
(Product, sku = "SKU-001")  -->  id = 101
```

Distinguish three mechanisms:

1. **Persistence context / first-level cache**: scoped to a single `Session`/`EntityManager`; manages loaded entities and identity state.
2. **Natural-ID cache**: when configured and enabled, can store mappings from natural ID to primary key across multiple sessions.
3. **Entity second-level cache**: when configured, can cache entity state by primary key across multiple sessions.

The two second-level caches in items 2 and 3 serve different purposes. Caching `SKU-001 -> 101` **does not mean** `Product #101`'s full data is in the entity cache. Once the primary key is resolved, Hibernate may still need to query the database to load the entity.

```mermaid
flowchart TD
    A["bySimpleNaturalId(Product).load('SKU-001')"]
    B["Session natural-ID resolution"]
    C["Natural-ID second-level cache (if enabled)"]
    D["Primary key id=101"]
    E["Session / entity second-level cache (if enabled)"]
    F["Database SELECT if needed"]
    G["Managed Product in Session"]

    A --> B
    B --> C
    B --> D
    C --> D
    D --> E
    E --> G
    E --> F
    F --> G
```

### 10.1. Enabling the Natural-ID Cache

Hibernate provides `@NaturalIdCache` on the entity:

```java
import org.hibernate.annotations.NaturalIdCache;

@Entity
@NaturalIdCache
public class Product {
    // ...
}
```

This is **one part of the configuration**, not sufficient on its own to guarantee an active second-level cache. The application also needs to select and configure a second-level cache provider compatible with your Hibernate version (such as JCache with a concrete cache implementation) and enable the required cache settings.

If you also want to cache entity state by primary key, add Hibernate's `@Cache` annotation with an appropriate strategy:

```java
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;
import org.hibernate.annotations.NaturalIdCache;

@Entity
@NaturalIdCache
@Cache(usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {
    // ...
}
```

The snippet above only illustrates **additional annotations on the entity**, not a second standalone entity. `READ_WRITE` is one concurrency strategy; the choice depends on update patterns and provider capabilities. Not all providers support every strategy identically.

**You do not need to enable the query cache just to use the natural-ID cache.** Hibernate's query cache is a separate mechanism for query result sets under its own configuration.

### 10.2. When Is the Natural-ID Cache Helpful?

The natural-ID cache is particularly worthwhile when:

- The application frequently receives SKUs/business keys from requests or messages.
- Natural keys are stable and rarely change.
- Many sessions repeat the same lookups.
- Second-level cache configuration fits the workload and deployment topology.

Conversely, if natural IDs change constantly, the key space is huge with low reuse, or caching overhead outweighs gains, JPQL with a unique index may be efficient enough.

### 10.3. Cache Consistency When Data Changes Outside Hibernate

When natural IDs change via a Hibernate session and proper transactions, Hibernate has mechanisms to update or invalidate related caches per configuration. However, if another service, batch SQL, stored procedure, or DBA tool modifies business key values directly, Hibernate **cannot automatically know** to update every active cache.

Establish cache invalidation/eviction policies, TTLs, or writer controls. When data mutates outside the ORM, verify your cache design rather than assuming a natural-ID lookup is always fresh.

## 11. How Hibernate Handles Uniqueness and Concurrency

### 11.1. Check-Then-Insert Still Has a Race Condition

This pattern is easily misunderstood:

```java
Product existing = session
    .bySimpleNaturalId(Product.class)
    .load(sku);

if (existing == null) {
    session.persist(new Product(sku, title));
}
```

If two transactions run this code concurrently, both may read that the SKU does not yet exist before either commits. This is a **check-then-insert race**. Using `@NaturalId` does not make the operation atomic.

Proper design must include:

- An actual `UNIQUE` constraint in the database.
- Transactions and exception-handling strategies when a transaction violates a constraint.
- A business policy for duplicates: return a "SKU already exists" error, re-read the record, or perform a controlled upsert if allowed.

After a constraint violation exception on `flush` or `commit`, the transaction/session may be in an invalid state. **Do not continue executing as if nothing happened within the same transaction.** Roll back and open a fresh unit of work if retrying or re-reading is needed.

### 11.2. Upsert and Natural ID Are Two Separate Concerns

`@NaturalId` supports identifying and loading entities by business key, yet `Session.byNaturalId(...)` itself is not an atomic "insert if missing, update if present" API.

If high-concurrency upserts are required, consider database-specific statements such as PostgreSQL `INSERT ... ON CONFLICT` combined with transactions/idempotency, noting that direct SQL bypasses Hibernate's persistence context and caches. After bulk or native SQL, plan how to synchronize affected contexts and caches.

### 11.3. Case-Sensitivity Rules

Discrepancies can occur:

- The application treats `sku-001` and `SKU-001` as the same code.
- Database collation treats them as two distinct values, or vice versa.
- Data from another API uses different Unicode normalization.

A consistent design chooses a **canonical representation** for both writes and reads, and ensures the database unique constraint/index shares the same semantics. Sometimes a dedicated normalized column or functional unique index such as `lower(...)` is needed, depending on the database and business rules.

Do not only call `trim()` or `toLowerCase()` ad-hoc at query time; every write path, import, and migration must obey the same rule.

## 12. Natural ID and `equals()/hashCode()`

`@NaturalId` **does not automatically generate** `equals()` or `hashCode()`. These are two related yet distinct concerns:

- Hibernate natural ID describes a business-level way to look up/identify entities.
- Java `equals/hashCode` defines how objects compare for equality and behave in `HashSet`/`HashMap`.

Some entities use an **immutable natural key** as the basis for `equals/hashCode`, especially when the key is assigned before persist and stays fixed throughout the lifecycle.

Conceptual example:

```java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof Product product)) {
        return false;
    }
    return sku != null && sku.equals(product.getSku());
}

@Override
public int hashCode() {
    return sku == null ? 0 : sku.hashCode();
}
```

This is a simplified illustration, **not a mandatory implementation for every entity**. In real applications, consider Hibernate proxies, inheritance, nulls before persist, and domain identity. Never add this implementation merely because `@NaturalId` is present.

**Specifically avoid using a mutable natural ID in `hashCode` for objects already stored in a `HashSet`.** If `username` changes from `OLD` to `NEW`, the hash code changes and the collection may fail to find the element afterward.

A surrogate primary key, an immutable business key, or a specialized equality strategy each has trade-offs. Choose based on entity lifecycle and domain rules, not a single annotation.

## 13. Practical Notes When Using Natural Keys in Real Systems

### 13.1. A Business Key Does Not Have to Be the Primary Key

Keeping a surrogate `@Id` is often preferable because:

- Short, stable primary keys make foreign keys, joins, and identity maps convenient.
- Natural IDs can be long, multi-column, or altered by business processes.
- An entity may have several business candidate keys; Hibernate's `@NaturalId` designates the chosen natural ID rather than replacing all other unique constraints.
- An independent `@Id` simplifies migrations when business code formats change.

Having a meaningful natural ID does not force every foreign key to reference it. Most JPA associations should still target the primary key; business codes serve API boundaries and lookups.

### 13.2. Do Not Store Secrets in a Natural ID

Avoid using auth tokens, password-reset codes, or guessable sensitive data as natural IDs for direct lookups and logging. If business logic needs token lookups, design secure hashes or lookup keys suited for authentication. Natural IDs can appear in logs, cache keys, indexes, and debug output.

### 13.3. Natural IDs with Soft-Deleted Entities

Suppose only one **active** product owns a SKU, while discontinued products remain in the table. Decide:

- Can a SKU be reused after soft delete?
- Should a natural-ID query return entities marked deleted?
- Does the database unique constraint apply to all rows or only active rows?

`@NaturalId` itself does not express conditional uniqueness by soft-delete status. If uniqueness applies only to active rows, design conditional unique indexes/constraints and clear query semantics. Do not automatically recycle SKUs while historical references still rely on that code.

### 13.4. In Multi-Tenant Systems

If a SKU is only unique within a tenant, use a matching composite natural ID or apply the system's tenant isolation mechanism consistently. Data access layers and cache keys must respect tenant context; never build natural-ID caches/keys from an unscoped code.

### 13.5. Indexes and Lookup Performance

A `UNIQUE` constraint is typically enforced by the database using a unique index or equivalent mechanism. Exact lookups by SKU can leverage that index, though execution plans still depend on table size, statistics, and SQL emitted by Hibernate.

When tuning, inspect actual SQL and execution plans on the target database. Do not assume the natural-ID loader is always faster than a JPQL query over a unique column when both ultimately hit the same index. Caching and persistence context benefits depend on actual usage patterns.

## 14. Business Flow Example: Receiving a Price Update Request by SKU

Suppose an API receives data from a commerce system:

```json
{
  "sku": "sku-001",
  "newPrice": 1250000
}
```

Recommended processing steps:

1. Normalize the SKU per agreed rules.
2. Open a suitable transaction and persistence context.
3. Look up the product via `bySimpleNaturalId` or a JPA repository.
4. If not found, return a clear error or apply the defined creation policy.
5. If found, verify update/tenant permissions and update allowed business attributes.
6. Commit the transaction; handle optimistic locking conflicts or invalid data if they arise.

A service using the Hibernate API:

```java
import java.math.BigDecimal;

import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public class ProductPriceService {

    private final SessionFactory sessionFactory;

    public ProductPriceService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public void changePrice(String rawSku, BigDecimal newPrice) {
        String sku = Product.normalizeSku(rawSku);

        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();

            try {
                Product product = session
                    .bySimpleNaturalId(Product.class)
                    .load(sku);

                if (product == null) {
                    throw new IllegalArgumentException(
                        "Unknown SKU: " + sku
                    );
                }

                // Assuming the actual entity has a price field
                // and a changePrice(BigDecimal) method.
                product.changePrice(newPrice);

                // Dirty checking writes the UPDATE in the transaction.
                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        }
    }
}
```

This service **illustrates architecture**; to run as-is, add `price` and `changePrice(BigDecimal)` to the `Product` entity in Section 4 along with matching schema/migrations.

You do not need to call `session.update(product)` on an entity loaded inside the same session; it is already managed. Hibernate performs dirty checking on flush/commit. To detect concurrent price updates across transactions, add `@Version` to the entity and build retry or error-reporting policies.

## 15. When to Use `@NaturalId` vs. Plain JPQL?

**`@NaturalId` fits well** when a business identifier is truly stable, queried repeatedly, has clear uniqueness rules, and the application accepts using a Hibernate extension. For a system performing frequent SKU lookups, the natural-ID loading API combined with a properly configured natural-ID cache can be helpful.

**JPQL or standard Spring Data repositories fit well** when provider independence is required, natural keys change often, queries involve multiple criteria, or a unique constraint is merely a data rule without needing dedicated natural-ID machinery.

| Scenario | Generally Reasonable Choice |
|---|---|
| Fetch entity by surrogate primary key | `EntityManager.find` / `Session.find` |
| Fetch entity by immutable SKU in a Hibernate app | `@NaturalId` + `bySimpleNaturalId` |
| Fetch entity by tenant + external code pair | `@NaturalId` on both fields + `byNaturalId` |
| Portable business query | JPQL/Criteria API or JPA repository |
| Only need database to reject duplicate codes | Unique constraint/index; `@NaturalId` is optional |
| Business key must change frequently | Consider JPQL with unique index, or `@NaturalId(mutable = true)` if clear benefit exists |
| Data requires high-concurrency upsert | Transaction + unique constraint + upsert strategy, **not solely** `@NaturalId` |
| Lookups repeated heavily across sessions | Consider `@NaturalIdCache` with an actual second-level cache provider |

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `@NaturalId` means Hibernate does not need `@Id`. | The entity still needs a primary key identifier per the JPA/Hibernate model. |
| `@NaturalId` and `@Column(unique = true)` are the same. | One describes the natural ID in the ORM; the other declares uniqueness for DDL. |
| Having a unique constraint lets you call `bySimpleNaturalId`. | `@NaturalId` must be declared so Hibernate recognizes the natural ID. |
| `EntityManager.find(Product.class, sku)` searches by natural ID. | `find` always looks up by primary key. |
| `bySimpleNaturalId` works with two natural ID fields. | Composite keys must use `byNaturalId(...).using(...).load()`. |
| `@NaturalIdCache` automatically enables cross-session caching. | A second-level cache provider and cache settings must be configured. |
| Having the natural-ID cache means no SQL is needed to load the entity. | Caching the natural-ID-to-PK mapping differs from caching entity state. |
| `mutable = true` solves everything when changing business keys. | Transactions, unique constraints, cache handling, and external references are still needed. |
| Checking non-existence before insert prevents duplicates. | Two transactions can both see "does not exist"; DB unique constraints prevent races. |
| `@NaturalId` defines `equals()/hashCode()` automatically. | Java equality must be designed separately for the domain and entity lifecycle. |
| A code unique within a tenant is globally unique. | Include tenant scope in the key or use a proper isolation strategy. |

## 17. Practice Exercises

**Exercise A — Finding a product by SKU.** Create a `Product` with `sku = "sku-001"`, persist it to a test database, and retrieve it using `bySimpleNaturalId`. Observe the `id` value and confirm the entity is managed in a new persistence context.

**Exercise B — Composite key.** Create two `InventoryItem` records with the same `externalCode = "P-100"` but different `tenantId` values. Use `byNaturalId(...).using("tenantId", ...).using("externalCode", ...)` to load each item accurately.

**Exercise C — Uniqueness violation.** Attempt to insert two `Product` records with the same SKU in two separate transactions. Observe the exception at `flush` or `commit`, roll back the failing transaction, and design an appropriate API error response.

**Exercise D — Mutable natural ID.** Declare `@NaturalId(mutable = true)` on a login name, rename it inside a transaction, and try looking up by the new name before/after `flush` to observe the synchronization mechanism.

**Exercise E — Natural-ID cache.** Configure a suitable second-level cache provider and enable `@NaturalIdCache`. Compare SQL counts across queries from **different sessions**, distinguishing natural-ID lookups from entity loads.

**Exercise F — Portability.** Rewrite the SKU lookup function using JPQL or the Criteria API without `unwrap(Session.class)`, and compare the responsibilities of both APIs.

## 18. Key Takeaways

- A natural key is a **business identifier**; `@NaturalId` helps Hibernate recognize and query by that identifier.
- `@Id` remains the **primary key**, suited for identity maps and ORM associations; the natural ID is a supplementary lookup path.
- Use `bySimpleNaturalId` for a **single field**, and `byNaturalId` with `using(...)` for **multiple fields**.
- Prefer **immutable** natural IDs, normalize input consistently, and clearly define uniqueness scope (especially in multi-tenant systems).
- Ensure a real `UNIQUE` constraint exists in the database; `@NaturalId` does not replace race-condition protection.
- `@NaturalIdCache` can improve cross-session lookup efficiency when second-level caching is configured, though it is neither the entity cache nor the query cache.
- When provider independence or flexible query predicates are needed, JPQL/Criteria remain valid choices.

### References

- [Hibernate ORM User Guide — Natural Ids](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#naturalid)
- [Hibernate ORM JavaDoc — `NaturalId`](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/annotations/NaturalId.html)
- [Hibernate ORM JavaDoc — `NaturalIdCache`](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/annotations/NaturalIdCache.html)
- [Jakarta Persistence Specification — Entity identity and queries](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
