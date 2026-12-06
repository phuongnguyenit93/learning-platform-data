# Handling EntityExistsException and Duplicate Identities in JPA

When persisting a new entity with Jakarta Persistence (JPA), an application can encounter errors related to **an already existing identity**: `EntityExistsException`, database primary key violations, duplicate UNIQUE business key errors, or exceptions forwarded by the JPA provider. At the API layer these errors look similar—"cannot create another record"—yet their **root causes, detection timing, and recovery paths are not the same**.

For example:

```java
Product first = new Product(42L, "BOOK-JPA");
Product second = new Product(42L, "BOOK-SPRING");

em.persist(first);
em.persist(second); // Identity collision may be detected inside the context.
```

Another case:

```text
Database already contains:
  product(id=42, sku='BOOK-JPA')

Fresh persistence context, Product#42 not loaded yet:
  em.persist(new Product(42, 'BOOK-OTHER'))

At INSERT/flush/commit:
  DB rejects because PRIMARY KEY(id=42) already exists.
```

And yet another case:

```text
Product#42: sku='BOOK-JPA'
Request creates Product#43: sku='BOOK-JPA'

PRIMARY KEYs differ.
Yet UNIQUE(tenant_id, sku) is still violated.
```

Do not apply the same "trick"—such as `em.merge(...)`, `em.clear()`, or an immediate retry—to all three scenarios.

> **Core principle:** When encountering an "already exists" error, determine **which kind of identity collided**, **where the error was detected**, and **whether the transaction is still usable**. Only accurate classification lets you choose the right business response, rollback, idempotency handling, retry, or ID-generation fix.

This article belongs to the **Errors and Recovery** chapter of the *Data Persistence Relational Access ORM JPA* module. It covers JPA entity identity, `persist`/`merge`, database errors, Spring Data JPA, transaction rollbacks, idempotency, and concurrency testing.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what **persistent identity** means and why two Java objects with the same ID are not necessarily the same managed instance.
2. Understand the contract and limits of `jakarta.persistence.EntityExistsException`.
3. Distinguish **identity collision inside the persistence context**, **duplicate primary key in the DB**, and **duplicate unique business key**.
4. Know why exceptions can surface at `persist`, `flush`, or `commit` depending on scenario and provider.
5. Avoid using `merge` as an uncontrolled "fix" for duplicate INSERT errors.
6. Understand the differences among assigned IDs, `IDENTITY`, `SEQUENCE`, and UUID IDs.
7. Analyze errors when a database sequence drifts out of sync with stored data.
8. Inspect cascading persist, detached entities, composite IDs, and shared primary keys.
9. Handle transaction failures on the principle: **roll back the failed attempt, use a new transaction when continuing is needed**.
10. Classify JPA, Bean Validation, Hibernate ORM, JDBC, and Spring translated exceptions.
11. Use database constraints to protect uniqueness under concurrent creation requests.
12. Design idempotency keys, conditional upserts, and valid conflict responses.
13. Write integration tests covering both single persistence contexts and two independent transactions.
14. Build a diagnostic checklist from the API down to the schema/database.

## 2. What Is Entity Identity?

In JPA, an entity has a **persistent identity** defined by its entity type and primary key value within the scope of the corresponding persistence unit.

```java
@Entity
@Table(name = "product")
public class Product {

    @Id
    private Long id;

    private String name;
}
```

`Product.class + id=42` is one identity in this entity model.

### 2.1. Three Concepts Not to Confuse

| Concept | Example | Role |
|---|---|---|
| Java object identity | `a == b` | Are they the exact same instance in the JVM? |
| JPA persistent identity | `Product#42` | Do they represent the same entity row under the mapping? |
| Database/business uniqueness | `PRIMARY KEY(id)` or `UNIQUE(tenant_id,sku)` | DB prevents duplicate tuples per constraint |

Two Java objects can carry the same ID while `a != b`:

```java
Product a = new Product(42L, "A");
Product b = new Product(42L, "B");

System.out.println(a == b); // false
```

They still share the **same persistent identity** if both represent `Product#42` in the same entity model.

### 2.2. Persistence Context Is an Identity Map

Within one persistence context, JPA manages **one managed instance per persistent entity identity**.

```java
Product a = em.find(Product.class, 42L);
Product b = em.find(Product.class, 42L);

System.out.println(a == b); // true while the entity remains managed
```

This is the persistence context's identity map, commonly called the first-level cache (L1).

### 2.3. Database Identities Can Be Tenant-Scoped

If a multi-tenant system uses separate databases/schemas, ID `42` in tenant A and ID `42` in tenant B can represent two different records depending on architecture. Never use a bare ID as a cross-tenant cache key or authorization proof.

If using a shared table with `tenant_id`, the primary key design may be a globally unique ID or composite `(tenant_id, id)`. Always distinguish the **JPA primary key model** from a **UNIQUE business key**.

---

## 3. What Is EntityExistsException?

`jakarta.persistence.EntityExistsException` is a Jakarta Persistence API exception typically used when a persist operation attempts to create an entity whose persistent identity already exists.

```java
import jakarta.persistence.EntityExistsException;
```

Under the JPA contract, when persisting an entity whose identity collides with an existing entity, `EntityExistsException` **may** be thrown at the `persist` call. In other situations, the failure surfaces only when the provider synchronizes SQL with the database—at `flush` or `commit`—and may appear as `EntityExistsException` or another appropriate `PersistenceException`.

### 3.1. Do Not Infer Exception Class Solely from the Word "Duplicate"

A duplicate PK reported by the database does not force the JPA provider to turn it into `EntityExistsException` specifically. The provider may throw or wrap an SQL constraint exception instead.

### 3.2. Do Not Infer Timing from `persist` Returning

```java
em.persist(product);
System.out.println("After persist");
```

Reaching `After persist` **does not prove the INSERT succeeded**. The SQL INSERT may not have been sent yet, and the transaction has not committed.

### 3.3. EntityExistsException Does Not Prove a Record Is Committed in the DB

A provider can detect an identity collision inside the persistence context before the database checks anything. A managed object with that ID might not be a committed row—it could be a new entity scheduled for INSERT in the same transaction.

### 3.4. EntityExistsException Is Not an Optimistic Locking Exception

`OptimisticLockException` represents a stale-version conflict under optimistic concurrency. A duplicate-PK INSERT and a stale-version entity UPDATE are two distinct business cases.

---

## 4. Entity Lifecycle Related to Duplicate Identity Errors

```text
Transient / New
      |
      | em.persist(...)
      v
Managed new ---- flush/INSERT ----> Managed persisted
      |
      | em.remove(...)
      v
Removed
      |
      | flush/DELETE
      v
Row deleted

Managed -- detach/clear/close --> Detached
Detached -- em.merge(...) ------> Managed COPY returned
```

### 4.1. New Entity

Not yet managed by the persistence context. It may have:

- No ID assigned yet because `@GeneratedValue` is used.
- A pre-assigned ID.
- A composite ID constructed from multiple attributes.

**Having an ID does not prove an object is a persisted entity.**

### 4.2. Managed Entity

Currently managed by the persistence context. For the same identity, calling `find` returns the current managed instance.

### 4.3. Detached Entity

Previously managed, now separated from the context (e.g., after `em.detach`, `em.clear`, or `em.close`). It retains its ID and field values, yet is no longer tracked by the context.

### 4.4. Removed Entity

Marked for deletion. Calling `persist` on a removed entity follows specific JPA state-transition rules; do not assume every removed instance behaves like a new entity.

### 4.5. Persist Is Not "Save Regardless of State"

`em.persist` transitions a **new entity** to managed and schedules an INSERT. Using `persist` on a detached instance is improper and can trigger `EntityExistsException` or `PersistenceException` depending on provider and timing.

---

## 5. Scenario A: Two Objects with the Same ID in One Persistence Context

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

Product first = new Product(42L, "First");
Product second = new Product(42L, "Second");

em.persist(first);
em.persist(second); // Identity conflict may be detected.

tx.commit();
```

Two objects share the JPA identity `Product#42`, yet are two separate Java instances. The persistence context cannot manage them independently as two distinct entities with the same identity.

### 5.1. When Is It Detected?

The provider may detect this right at the second `persist`, or later when processing persistence operations. Do not write correctness logic relying on one fixed moment.

### 5.2. Common Causes

- A DTO mapper recreates an entity instance with an existing ID.
- Mapping twice in the same request creates two `Product` objects sharing the same assigned ID.
- Child cascades referencing the same entity construct two objects with the same ID.
- Merging two object graphs from multiple requests into one context without resolving identity.
- Code calls `new Product(existingId, ...)` instead of obtaining the appropriate managed reference.

### 5.3. Do Not Use `em.clear` as a "Cure" for Identity Conflicts

`em.clear()` detaches all managed entities and can discard unflushed pending changes, yet **it does not allow the database to store two rows with the same PRIMARY KEY**. If you keep inserting the same key, the database will still reject it.

### 5.4. Right Approach When the Entity Already Exists

If the intent is to **update an existing entity**, retrieve the managed instance:

```java
Product managed = em.find(Product.class, 42L);

if (managed == null) {
    throw new ProductNotFoundException(42L);
}

managed.rename("Updated name");
```

Do not instantiate another `new Product` with ID 42 and call `persist`.

### 5.5. When the Intent Is Creating a New One

Never reuse an already issued ID. If the application allocates IDs, fix the ID-generation algorithm; if the DB/JPA generates IDs, let the generator handle it.

---

## 6. Scenario B: Primary Key Collides with an Existing Database Row

Suppose the table has:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    name VARCHAR(200) NOT NULL
);

INSERT INTO product(id, sku, name)
VALUES (42, 'BOOK-JPA', 'Learn JPA');
```

A completely fresh persistence context:

```java
em.persist(new Product(42L, "Another title"));
em.flush();
```

When the provider attempts to INSERT ID 42, the database rejects it because the PRIMARY KEY already exists.

### 6.1. DB PK Collision Differs from L1 Identity Collision

In a fresh context, JPA has not loaded `Product#42`. There are not "two managed objects with the same ID in L1," yet **the database already has the row**.

### 6.2. Classify by Actual Cause, Not Assumptions

The error may pass through:

```text
Database unique/PK violation
    |
    v
JDBC SQLException / SQLIntegrityConstraintViolationException
    |
    v
Hibernate ORM constraint exception (if using Hibernate)
    |
    v
JPA PersistenceException / RollbackException
    |
    v
Spring translated DataIntegrityViolationException
    (depending on boundary and framework)
```

Not every stack has all those layers or the exact same nesting order.

### 6.3. Do Not Catch Every PersistenceException and Return "Already Exists"

`PersistenceException` can also wrap connection errors, SQL syntax issues, mapping bugs, or transaction failures. Conclude duplicate only when **the constraint/SQLState/vendor code is verified** or reliable business evidence exists.

### 6.4. Database Constraints Are the Reliable Guardrail

`PRIMARY KEY` is enforced by the DB at INSERT time and resolves concurrent conflicts. Calling `existsById` before INSERT does not replace it.

---

## 7. Scenario C: Duplicate UNIQUE Business Key, Different ID

Entity:

```java
@Entity
@Table(
    name = "product",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_product_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "sku", nullable = false)
    private String sku;

    // ...
}
```

Rows:

| id | tenant_id | sku |
|---:|---|---|
| 42 | shop-a | BOOK-JPA |
| 43 | shop-b | BOOK-JPA |

Both are valid if uniqueness is scoped to `(tenant_id, sku)`.

However, adding `Product#44` with `tenant_id=shop-a, sku=BOOK-JPA` violates `uk_product_tenant_sku` even though **the new ID is 44**.

### 7.1. Do Not Call Every UNIQUE Conflict EntityExistsException

A UNIQUE business key conflict may be reported as a database constraint violation; it does not mean the JPA identity already existed.

### 7.2. Why Does This Distinction Matter?

If a handler receives an `sku` conflict and blindly calls `merge` with the new ID, it solves nothing. A business decision is required:

- Return an error that the SKU is already in use.
- Return the existing resource if this is a verified idempotent retry.
- Update the existing resource if the API contract explicitly specifies upsert by SKU.
- Generate another SKU if an automated allocation workflow allows it.

### 7.3. Database Migrations Are Where Real UNIQUE Constraints Live

`@UniqueConstraint` describes schema metadata. Production systems normally manage tables via migrations; the annotation **does not add constraints automatically** when schema generation is disabled.

### 7.4. UNIQUE and Null Semantics Vary Across Databases

Many DBs permit multiple NULL values inside a UNIQUE constraint under their specific semantics. If a business key must always be present, combine `NOT NULL` with `UNIQUE` and application validation.

---

## 8. Sample Entity: Assigned ID and Business Uniqueness

To control identity issues clearly, use an entity with an **assigned ID**:

```java
package com.example.catalog.persistence;

import jakarta.persistence.*;

@Entity
@Table(
    name = "catalog_product",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_product_tenant_sku",
            columnNames = {"tenant_id", "sku"}
        )
    }
)
public class CatalogProduct {

    @Id
    @Column(name = "product_id")
    private Long id;

    @Column(name = "tenant_id", nullable = false, length = 64)
    private String tenantId;

    @Column(name = "sku", nullable = false, length = 64)
    private String sku;

    @Column(name = "product_name", nullable = false, length = 200)
    private String name;

    @Version
    @Column(name = "row_version")
    private Long version;

    protected CatalogProduct() {
    }

    public CatalogProduct(
            Long id,
            String tenantId,
            String sku,
            String name
    ) {
        if (id == null || id <= 0) {
            throw new IllegalArgumentException("Invalid ID");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Tenant is required");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }

        this.id = id;
        this.tenantId = tenantId;
        this.sku = sku;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public Long getVersion() { return version; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        this.name = newName;
    }
}
```

Illustrative SQL schema:

```sql
CREATE TABLE catalog_product (
    product_id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    sku VARCHAR(64) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    row_version BIGINT NOT NULL,
    CONSTRAINT uk_product_tenant_sku
        UNIQUE (tenant_id, sku)
);
```

In this assigned-ID example, **the caller or an ID allocation service** must supply new IDs. `@Version` is managed by the JPA provider; never let requests set it directly.

### 8.1. Basic Constructor Checks Do Not Replace UNIQUE

The constructor knows SKU is not blank, yet cannot prove no other row across the database holds that SKU. Database UNIQUE is still required.

### 8.2. @Version Does Not Prevent Two INSERTs with the Same PK

Optimistic versioning handles stale updates on the same persisted entity. Two concurrent INSERTs with the same primary key are resolved by PK uniqueness in the database, not `@Version`.

### 8.3. Only Use Entity Fields Belonging to the Authorized Tenant

Do not trust `tenantId` from a client payload. The service obtains the tenant from the security context / server-side contract and applies it to entities and queries.

---

## 9. Persist Means "Create New"

A Java SE-style service:

```java
public void createProduct(
        EntityManager em,
        long id,
        String authorizedTenant,
        String sku,
        String name
) {
    CatalogProduct product = new CatalogProduct(
        id,
        authorizedTenant,
        sku,
        name
    );

    em.persist(product);
}
```

This method assumes **the caller already opened a transaction** and will flush/commit. Returning from `em.persist` does not prove creation succeeded.

### 9.1. Do Not Put Transactions Inside Entities

Entities should not call `EntityManager` to check whether they can be persisted. Services/repositories orchestrate persistence; entities enforce local domain invariants.

### 9.2. Do Not Use EntityExistsException to Switch Automatically to Update

Semantically wrong if the API is defined as "POST create new":

```java
try {
    em.persist(newProduct);
} catch (EntityExistsException ex) {
    em.merge(newProduct);
}
```

If a user only has create permission without update permission, turning a conflict into an update can bypass authorization.

### 9.3. Idempotent Create Is a Separate API Contract

If repeating a request with the same `requestKey` should return the prior outcome, build an explicit idempotency system. Do not treat "duplicate ID means retry" as a general rule.

---

## 10. Why Calling Persist Twice on the Same Managed Instance Usually Does Not Create Two INSERTs

```java
CatalogProduct product = new CatalogProduct(
    100L, "shop-a", "BOOK-100", "Persistence"
);

em.persist(product);
em.persist(product);
```

For **the exact same already-managed instance**, the second `persist` does not mean inserting a second row. Contrast that with:

```java
em.persist(new CatalogProduct(
    100L, "shop-a", "BOOK-100", "Persistence"
));
em.persist(new CatalogProduct(
    100L, "shop-a", "BOOK-101", "Different object"
));
```

Two distinct objects attempt to use the same persistent identity. The provider can report an identity collision.

### 10.1. Object Reference Matters

`a == b` means both variables point to the same object. `a.getId().equals(b.getId())` only means the ID values match, not that they are the same managed instance.

### 10.2. equals/hashCode Do Not Determine DB Identity Correctness

Proper `equals`/`hashCode` make collections behave sensibly, but do not override PK/UNIQUE constraints. Two objects that are equal under Java equality can still be two separate instances in the persistence context.

### 10.3. Do Not Hack equals to Avoid EntityExistsException

Deleting `equals` or changing it to reference equality will not make the database allow duplicate PKs.

---

## 11. Application-Assigned IDs and ID-Reuse Traps

Assigned IDs fit when:

- IDs come from an authoritative upstream system.
- A non-colliding allocation algorithm exists across instances.
- Legacy data requires keeping existing IDs.
- The ID is a domain composite natural key.

Common mistakes causing duplicates:

```java
long id = 1L; // hard-coded for every request
CatalogProduct p = new CatalogProduct(
    id, tenant, sku, name
);
em.persist(p);
```

Or:

```java
long nextId = repository.findMaxId() + 1;
em.persist(new CatalogProduct(nextId, ...));
```

### 11.1. MAX(id)+1 Is Unsafe Under Concurrency

Two transactions both read `MAX(id)=100` and both pick `ID=101`. One will hit a PK conflict. Do not try to fix this by "sleeping a few milliseconds."

### 11.2. Use an ID Generator with a Clear Uniqueness Contract

- Database sequence/identity.
- UUID generated cleanly and backed by constraints.
- Distributed ID service/algorithm with accurate node configuration.
- Composite keys with clear authority/constraints.

### 11.3. Duplicate IDs After Restore/Import

Importing data with large IDs while leaving sequences unsynchronized can make newly generated IDs collide with old rows. This is an operations/migration bug, not a reason to switch all writes to `merge`.

---

## 12. @GeneratedValue and Strategy Choices

Entity:

```java
@Entity
public class GeneratedProduct {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected GeneratedProduct() {
    }

    public GeneratedProduct(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
```

### 12.1. IDENTITY

The database normally assigns the ID during INSERT. The provider may have to execute INSERT early to obtain the generated ID. Consequently, constraint exceptions may surface close to `persist`, though **timing is not guaranteed to be identical across all providers, dialects, or transaction flows**.

### 12.2. SEQUENCE

The provider can fetch numbers from a sequence before INSERT; the generated ID is assigned before the row exists in the DB. `id != null` does not prove INSERT or commit succeeded.

### 12.3. TABLE/AUTO

`TABLE` carries its own cost and concurrency semantics; `AUTO` lets the provider pick a strategy based on database and configuration. Do not assume `AUTO` always equals `IDENTITY`.

### 12.4. Do Not Manually Set IDs When the Provider Owns ID Generation

If the mapping uses `@GeneratedValue`, let the generator assign IDs per contract. Setting IDs via reflection or setters can confuse provider state detection or cause duplicates.

### 12.5. Duplicate Generated IDs Signal an Issue to Investigate

If a normal generator repeatedly emits duplicate IDs, inspect:

- Database sequence/identity counters after imports.
- Migrations.
- Multi-node / generator allocation configuration.
- Hibernate pooling/optimizer strategy.
- Database restores or manual inserts.
- Sequence increment/allocation mismatches.

Blindly retrying can mask an infrastructure bug.

---

## 13. Sequence Drift After Data Imports

Suppose a PostgreSQL table has:

```text
catalog_product:
  product_id = 1 .. 5000

sequence next value = 100
```

If the generator uses this sequence, new INSERTs can hit PK conflicts when issued IDs already exist.

### 13.1. Diagnosis

Compare:

1. Current maximum primary key in the table.
2. JPA XML/annotation sequence mappings.
3. The sequence object and its actual state.
4. Provider allocation size / optimizer strategy.
5. Whether multiple nodes hold pooled ID ranges.
6. Whether manual imports inserted explicit IDs.

### 13.2. Do Not Run "Set Sequence = MAX(id)+1" While the System Is Actively Writing

Adjusting a sequence while multiple application nodes are still allocating IDs creates races with in-memory allocated ranges. Use a maintenance plan, verify provider allocation strategy, quiesce or coordinate writers, and test in staging.

### 13.3. Do Not Assume Sequences Always Increment by 1

`@SequenceGenerator(allocationSize=50)` and provider optimizers can allocate in blocks. The database sequence step and application allocation size must align.

### 13.4. Recovery After Fixing

After fixing the generator, evaluate previously failed requests: did they commit or not, do they have idempotency keys, and are there external side effects? Do not unconditionally replay INSERTs.

---

## 14. Do UUIDs Eliminate Duplicate Risks Completely?

UUIDs reduce collision probability when properly generated, yet:

- Database PRIMARY KEY/UNIQUE constraints must still exist.
- Bugs can reuse the same UUID.
- Clients may resend an ID from an old request.
- Copying data across environments can create duplicates.
- A service may attempt to create the same business key with different UUIDs.

### 14.1. A UUID Is an Identity, Not an Idempotency Key by Default

Two requests creating the same business product with two different generated UUIDs can still create two rows if no UNIQUE business key or idempotency contract exists.

### 14.2. Server-Generated vs. Client-Generated IDs

Define the contract clearly. If the server issues IDs, clients should not override them. If client-supplied IDs are allowed, authorization and duplicate handling must define explicit semantics (such as idempotent PUT on a fixed URI).

### 14.3. Check Serialization

Java UUID ↔ database UUID/BINARY/CHAR representations have mapping and indexing trade-offs; do not switch strategies solely to dodge a duplicate PK bug without diagnosing the root cause.

---

## 15. Composite Primary Keys and @EmbeddedId

Example line-item table with primary key `(order_id, line_no)`:

```java
@Embeddable
public class OrderLineId implements Serializable {

    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_no")
    private Integer lineNo;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNo) {
        this.orderId = orderId;
        this.lineNo = lineNo;
    }

    // equals/hashCode across all key fields.
}
```

Entity:

```java
@Entity
@Table(name = "order_line")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @Column(nullable = false)
    private String sku;

    protected OrderLine() {
    }

    public OrderLine(OrderLineId id, String sku) {
        this.id = id;
        this.sku = sku;
    }
}
```

### 15.1. Composite Identity Collision

`(orderId=10, lineNo=1)` and `(orderId=10, lineNo=1)` represent the same PK even if the Java objects are distinct instances.

### 15.2. Line Number Allocation Race

If two transactions both compute `COUNT(lines)+1` to assign `lineNo`, both can choose the same number. The PK will block one, yet you still need a safe line-number allocation scheme or proper serialization on the parent Order.

### 15.3. equals/hashCode on Embedded Keys

Composite key classes need equality/hash semantics matching JPA identity and consistent with the DB. Mutating key fields after an entity is managed is risky, not a way to resolve duplicates.

### 15.4. Changing Keys Differs from Updating Normal Attributes

If you need to move an OrderLine to another Order, design a domain operation creating a new entity/identity or an explicit migration rather than mutating a managed entity's key.

---

## 16. @MapsId and Shared Primary Keys

An `OrderDetails` sharing its PK with `Order`:

```java
@Entity
public class OrderDetails {

    @Id
    private Long id;

    @MapsId
    @OneToOne(optional = false)
    private SalesOrder order;

    private String notes;
}
```

`@MapsId` derives the dependent entity's identity from the parent entity. If code creates **two OrderDetails** for the same Order, both share the same PK even when instantiated as two new Java objects.

### 16.1. Do Not Create the Dependent Entity Twice

If an Order has at most one Details row, before creating determine whether the business operation is:

- Initial creation.
- Updating existing Details.
- Ignoring a duplicate request.
- Returning a conflict because it already exists.

### 16.2. Cascade Does Not "Merge" Two Dependents

`CascadeType.PERSIST` merely propagates the persist operation across the graph. It does not pick one of two objects with the same ID as the source of truth.

### 16.3. FK and PK Uniqueness Remain Necessary

Shared keys are enforced in the DB via PRIMARY KEY and foreign key constraints. JPA mappings express the relationship but do not replace physical constraints.

---

## 17. Cascading Persist Can Expose Duplicate Entity Identities

Example where `Order` references an existing `Customer`:

```java
@ManyToOne(cascade = CascadeType.PERSIST)
private Customer customer;
```

If code runs:

```java
Customer customer = new Customer(existingCustomerId);
Order order = new Order(customer);

em.persist(order); // cascade persist may reach customer.
```

While the DB already contains a Customer with that ID, cascade persist may try to insert another Customer instead of simply linking the existing one.

### 17.1. Do Not Cascade Persist Reference Entities by Default

For `@ManyToOne` pointing to Customer, Product, Country, Currency, or shared master data, normally do not cascade PERSIST when the referenced entity has an independent lifecycle.

### 17.2. Use Managed References Properly

```java
Customer customer =
    em.getReference(Customer.class, customerId);

Order order = new Order(customer);
em.persist(order);
```

`getReference` obtains a managed reference by ID without necessarily issuing an immediate SELECT. **It does not confirm the row exists or that the user is authorized to use that ID**; the DB FK or later proxy access will catch issues.

### 17.3. When Ownership/Tenant Must Be Verified

Query Customer within the authorized scope instead of using `getReference` alone. Reference locking is a separate concern; a reference object does not prove authorization.

### 17.4. CascadeType.ALL Is Not a Safe Default

`ALL` includes remove; on shared master-data associations it can trigger unintended deletions. Design cascades around aggregate ownership.

---

## 18. Persist or Merge When an ID Is Present?

A common misconception:

> "If the object has an ID use merge; if it has no ID use persist."

That is **not a JPA rule**.

### 18.1. A Brand-New Entity with an Assigned ID Has an ID

```java
CatalogProduct newProduct = new CatalogProduct(
    9001L, "shop-a", "BOOK-9001", "New item"
);

em.persist(newProduct);
```

It is a new entity even though its ID is non-null.

### 18.2. A Detached Entity Can Have an ID

```java
CatalogProduct detached = ...; // loaded from a previous EM
CatalogProduct managed = em.merge(detached);
```

This is a separate state-reattachment/update workflow.

### 18.3. merge Does Not Make the Detached Instance Managed

```java
CatalogProduct managed = em.merge(detached);
System.out.println(managed == detached); // Not guaranteed to be true.
```

JPA returns a managed instance containing the merged state. Callers should continue working with the **returned managed value**.

### 18.4. Merge Can INSERT When the Entity Does Not Exist

Depending on state/ID/version/provider, merging an object without an existing row can execute an INSERT. Therefore do not treat `merge` as "update-only" or "safe when duplicate."

### 18.5. Merge Does Not Resolve UNIQUE Business Keys

If the source object has a different ID yet a duplicate SKU, merge can still cause the DB to throw a UNIQUE violation.

---

## 19. Why Using Merge to "Fix" EntityExistsException Is Dangerous

Consider an API:

```text
POST /products
body: { "id": 42, "name": "Attacker-controlled" }
```

If `Product#42` already exists, a create request should return a conflict or apply an idempotency contract. Yet code like:

```java
try {
    em.persist(product);
} catch (EntityExistsException ex) {
    em.merge(product);
}
```

can turn a create request into **overwriting an existing record**, potentially bypassing authorization.

### 19.1. The Prior Transaction Error Remains Unresolved

When persist/flush fails, the transaction may already be rollback-only. Calling `merge` in the same transaction does not guarantee it can commit.

### 19.2. Data Loss from Detached Fields

Merge can copy null/default fields from the payload onto the managed entity, overwriting fields the client had no permission to edit.

### 19.3. Optimistic Version Unhandled

If the entity is versioned, detached state may be stale; merge can raise `OptimisticLockException` instead of resolving a duplicate.

### 19.4. Correct Approach by Intent

- **Create-only:** persist the new entity; on duplicate return conflict or reconcile idempotency.
- **Update-only:** load the managed entity within authorized scope, apply changes, check version.
- **Upsert:** explicitly define the key, updatable fields, database atomicity, and conflict policy.
- **Idempotent replay:** look up operation outcome by request key rather than re-writing blindly.

---

## 20. Spring Data JPA `save` Does Not Equal SQL INSERT

Spring Data JPA commonly uses:

```java
Product saved = repository.save(product);
```

Yet `save` chooses between `persist` and `merge` depending on how it detects whether the entity is new.

### 20.1. `isNew` Detection

Spring Data JPA typically checks the version attribute (if an appropriate non-primitive version exists), the ID, or a custom `Persistable.isNew()` to determine state. With assigned IDs, if not configured properly, a brand-new object with `id != null` may be treated as existing and routed through `merge`.

### 20.2. Why Does This Matter?

You may intend an API to be **create-only**, while `repository.save` calls `merge` and fails to enforce "must not update if ID already exists."

### 20.3. When Strong Create-Only Semantics Are Needed

Use a service calling EntityManager `persist` explicitly, backed by DB PK/UNIQUE constraints. When using Spring Data repositories, understand your `isNew` strategy and never treat `save` as proof that uniqueness was checked.

### 20.4. saveAndFlush Is Not Commit

`saveAndFlush` triggers a flush, surfacing certain errors earlier, yet the transaction still has not committed. Do not emit a "created" event before commit just because `saveAndFlush` returned.

### 20.5. New-Entity Detection Does Not Replace DB Uniqueness

Even when Spring picks `persist` accurately, two concurrent requests can still attempt the same SKU or assigned ID. DB constraints remain the final barrier.

---

## 21. Error Detection Timing: persist, flush, commit

Timeline:

```text
BEGIN TRANSACTION
    |
    v
em.persist(newProduct)
    |   may detect identity collision
    |   or may only schedule INSERT
    v
em.flush()
    |   may execute INSERT
    |   may detect DB duplicate PK / UNIQUE
    v
tx.commit()
    |   may flush pending changes
    |   may detect deferred constraints / commit failure
    v
COMMITTED (only if commit actually succeeded)
```

### 21.1. Error Right at persist

Usually involves provider state/identity conflicts in the persistence context, or eager SQL due to IDENTITY generation/flush behavior.

### 21.2. Error at flush

The database may reject the INSERT, or the provider detects entity conflicts while synchronizing.

### 21.3. Error at commit

If no prior flush ran or database constraints are checked at commit (such as certain deferred constraints), the exception surfaces at the commit boundary.

### 21.4. Exceptions May Be Wrapped

For example, resource-local `tx.commit` may wrap errors in `RollbackException` or another `PersistenceException`; Spring's transaction interceptor can also translate/wrap them.

### 21.5. Do Not Return HTTP 201 Just Because `persist` Returned

Confirm creation only after the transaction commits cleanly. With a `@Transactional` proxy, commit occurs outside the method body before the transactional call fully returns control to the caller.

---

## 22. Does Flush Help Catch Errors Early?

```java
em.persist(product);
em.flush();
```

Yes. For non-deferred DB constraints when SQL executes during flush, you can observe duplicates before the rest of the method continues.

However:

- `flush` does not commit.
- Another transaction can cause conflicts/commit outcomes affecting subsequent work.
- DBs may have deferred constraints.
- Flush synchronizes **many dirty managed entities**, not just Product.
- Commit-time errors can still occur.
- After a flush failure, the transaction may no longer be usable.

### 22.1. Flushing for the Right Reasons

Useful when:

- You need to detect DB errors before later steps in **the same DB transaction**.
- You need to check FK/UNIQUE right when SQL executes.
- You want to test specific persistence behavior.

Do not:

- Flush and then send emails/payments before commit.
- Flush and assume the resource is permanently created.
- Catch a duplicate and continue inserting other rows inside the failed transaction.

### 22.2. Constraint Deferrability

Some databases support constraints checked at transaction end. With deferred constraints, flush can pass while commit fails. Hence **no flush replaces commit confirmation**.

---

## 23. Exception Taxonomy: Same Business Error, Different Java Classes

| Exception | Namespace | Typical meaning |
|---|---|---|
| `EntityExistsException` | `jakarta.persistence` | JPA entity identity already exists in persist context |
| `PersistenceException` | `jakarta.persistence` | General persistence failure |
| `RollbackException` | `jakarta.persistence` | Transaction commit could not succeed |
| `OptimisticLockException` | `jakarta.persistence` | Optimistic version conflict |
| `EntityNotFoundException` | `jakarta.persistence` | Referenced entity does not exist per semantics |
| `ConstraintViolationException` | `jakarta.validation` | Bean Validation constraint violated on Java bean |
| `ConstraintViolationException` | `org.hibernate.exception` | Hibernate ORM reporting database constraint violation |
| `DataIntegrityViolationException` | `org.springframework.dao` | Spring data access translation for integrity error |
| `DuplicateKeyException` | `org.springframework.dao` | Spring subtype when duplicate key is classified accordingly |
| `SQLIntegrityConstraintViolationException` | `java.sql` | JDBC-level integrity error |
| `SQLException` | `java.sql` | General base class for JDBC errors |

### 23.1. The Two `ConstraintViolationException` Classes Are Completely Different

```java
jakarta.validation.ConstraintViolationException
org.hibernate.exception.ConstraintViolationException
```

The first holds a set of `ConstraintViolation<?>` for bean fields; the second can hold a constraint name/SQL exception when the DB rejects a write.

### 23.2. Not Every Database Duplicate Is EntityExistsException

Providers may retain the underlying SQL constraint exception and wrap it. Applications should classify by cause/constraint semantics rather than demanding one specific class.

### 23.3. Spring Exception Translation Also Depends on Boundary

A repository bean with `@Repository`/Spring exception translation can emit `DataIntegrityViolationException`. Yet an exception at commit phase via a transaction interceptor may have a different wrapper depending on the stack. API handlers must understand the real path.

### 23.4. Do Not Catch Throwable or Every RuntimeException and Return 409

Database outages, null dereferences, or mapping bugs are not duplicate conflicts. Misclassification harms observability and misleads clients into improper retries.

---

## 24. Reading SQL Causes: SQLState, Vendor Code, Constraint Name

An SQL constraint violation typically carries:

- SQLState.
- Vendor-specific numeric error code.
- Constraint name.
- Table/index name.
- Driver message.
- Original SQL exception in the cause chain.

Common examples (verify against your target driver/DB/version):

| Database | Common sign of a UNIQUE violation |
|---|---|
| PostgreSQL | SQLSTATE `23505` |
| MySQL/MariaDB | Duplicate entry vendor error `1062`, SQLSTATE typically `23000` |
| SQL Server | Vendor errors such as `2601`/`2627` |
| Oracle | `ORA-00001` |
| H2 | Often uses `23505` in many modes |

### 24.1. Do Not Rely on SQLState Class 23 Alone to Claim Duplicate

`23xxx` covers integrity constraints including FK, NOT NULL, CHECK, and UNIQUE. Distinguishing them accurately requires driver-specific codes or constraint names.

### 24.2. Constraint Names Are Very Useful

`uk_product_tenant_sku` lets you return "SKU is already used in this shop"; `catalog_product_pkey` points to a primary key conflict. Still, extracting constraint names is provider-specific and can vary by dialect/driver.

### 24.3. Do Not Freely Parse Error Messages into Business Logic

Message text can change by locale, database version, or driver. Without stable codes/constraint metadata, use reliable post-rollback lookup/diagnostics rather than `contains("duplicate")`.

### 24.4. Do Not Expose Raw SQL/Constraint Details in APIs

Logs can retain safe metadata for debugging, while client responses should use stable codes like `PRODUCT_ID_ALREADY_EXISTS` or `SKU_ALREADY_EXISTS`, never raw SQL text that could contain PII.

---

## 25. Transactions After EntityExistsException: Rollback Is the Safe Default

This is a core principle in the **Errors and Recovery** chapter.

```java
EntityTransaction tx = em.getTransaction();

tx.begin();
try {
    em.persist(product);
    em.flush();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }

    throw ex;
}
```

### 25.1. Why Must You Roll Back?

A persistence error inside a transaction can mark it rollback-only or leave the persistence context in an unreliable state. Even if a provider/DB allows special handling for certain statement errors, never assume you can continue the same transaction.

### 25.2. In PostgreSQL, Statement Errors Normally Render the Transaction Unusable

In a normal transaction, after an SQL error, subsequent statements fail with "current transaction is aborted" until rollback. This is a concrete example showing why catching the exception **does not heal the database transaction**.

### 25.3. Do Not Keep Using EntityManager After a Failed Flush as If Nothing Happened

After rollback or a failed persistence operation, end the attempt and use a fresh transaction/persistence context if you need to retry or read outcomes. Do not rely on managed objects from a failed attempt to infer committed state.

### 25.4. Do Not Simply Call `em.clear` After an Error

`em.clear()` detaches entities; it **does not roll back** the database transaction, delete duplicate rows, or fix sequence/cascade logic.

### 25.5. Exceptions from Business Prechecks Differ from SQL Failures

If a service detects an existing SKU **before sending an INSERT**, it can reject per transaction policy. Once an error occurs at flush/DB level, always respect the actual transaction state rather than treating it like a pure business validation exception.

---

## 26. Resource-Local Transactions with a Fresh EntityManager per Attempt

A safe skeleton:

```java
public long createOnce(
        EntityManagerFactory emf,
        CreateProductCommand command
) {
    EntityManager em = emf.createEntityManager();

    try {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        try {
            CatalogProduct product =
                new CatalogProduct(
                    command.id(),
                    command.tenantId(),
                    command.sku(),
                    command.name()
                );

            em.persist(product);
            em.flush();

            tx.commit();
            return product.getId();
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
```

`CreateProductCommand` is an application-defined DTO.

### 26.1. Do Not Use EntityTransaction When the EM Is JTA-Managed

The example above is **resource-local JPA**. With a Spring/JTA container-managed EntityManager, the transaction manager owns begin/commit/rollback.

### 26.2. Open a New Context When Classifying Outcomes

If after a duplicate you need to inspect the existing record, let the original transaction roll back first, then use a **new transaction/context** or appropriate repository call. Do not query using a broken session.

### 26.3. Do Not Turn an Exception into Success Before Knowing the Outcome

If the error is a duplicate PK, that does not mean this specific request succeeded earlier. Another user may have claimed that ID, or a data migration may have skewed the generator.

---

## 27. Spring @Transactional: Commit Normally Occurs After the Method Body

```java
@Service
public class ProductCreationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public long create(CreateProductCommand command) {
        CatalogProduct product = new CatalogProduct(
            command.id(),
            command.tenantId(),
            command.sku(),
            command.name()
        );

        em.persist(product);

        return product.getId();
    }
}
```

The method body can return the ID before the transaction interceptor flushes/commits. Callers can consider the operation successful only after the transactional call completes without error.

### 27.1. A try/catch Inside the Method May Miss Commit Failures

```java
@Transactional
public long create(...) {
    try {
        em.persist(product);
        return product.getId();
    } catch (EntityExistsException ex) {
        // May not execute because the error surfaces after the method body.
    }
}
```

### 27.2. Separate Transaction Boundaries and Classification Across Layers

An architecture:

```text
Controller / Coordinator
    |
    +-- calls ProductCreationService.createOnce(...)
           | @Transactional
           | persist -> flush/commit
           v
         success / failure
    |
    +-- classify failure outside the transaction
    +-- if needed, open new transaction to read existing outcome
    +-- return HTTP response
```

### 27.3. Self-Invocation

If a `@Transactional` method is called via `this.createOnce()` inside the same Spring proxy-based bean, transaction advice can be bypassed. Split services or use appropriate transaction orchestration.

### 27.4. Checked Exceptions and Rollback Rules

Spring rolls back by default on unchecked exceptions and errors in many configurations, whereas checked exceptions and custom rollback policies need verification. When a persistence failure occurs, never "try to commit" simply because an exception was caught.

---

## 28. When Should You Return 409 Conflict?

A create-only POST can return `409 Conflict` if the resource identifier/business key already exists and the request lacks update semantics.

| Scenario | Outcome direction |
|---|---|
| Client supplied ID, ID already used by someone else | 409 or domain conflict code |
| SKU already exists in tenant | 409 or `SKU_ALREADY_EXISTS` code |
| Idempotent retry, same key and same payload already processed | Return original outcome per contract |
| Same idempotency key with different payload | 409/validation conflict |
| ID collision due to broken sequence | System error; investigate generator; do not blame client |
| DB unavailable | Server error/retry policy; do not pretend duplicate |
| Stale optimistic version on update | 409/412 per API precondition |
| Duplicate create from two concurrent requests | One succeeds, one gets conflict/idempotent result |

### 28.1. 409 Is Not the Only Rule

Depending on the API contract, creates with client-chosen URIs may use idempotent `PUT`, or `POST` with an idempotency key; some conflicts may be represented as `422` or other codes. What matters is **consistent semantics**.

### 28.2. Do Not Report "Exists" If Doing So Leaks Another Tenant's Resource

In multi-tenancy, an ID outside authorized scope may return 404 per security policy rather than "this ID belongs to tenant B."

### 28.3. Do Not Expose Constraint Names in Responses

`uk_product_tenant_sku` is internal metadata. Responses can look like:

```json
{
  "code": "SKU_ALREADY_EXISTS",
  "message": "SKU is already used in this shop"
}
```

---

## 29. Race Risks of `existsById` and `existsBySku`

A familiar mistake:

```java
if (!repository.existsById(id)) {
    repository.save(newProduct);
}
```

Two concurrent requests:

```text
Time      Transaction A               Transaction B
-------------------------------------------------------
T1        SELECT id=42 -> absent
T2                                    SELECT id=42 -> absent
T3        INSERT id=42
T4                                    INSERT id=42
T5        COMMIT
T6                                    PK violation / rollback
-------------------------------------------------------
```

### 29.1. Prechecks Only Improve UX

They can fail fast for most requests, yet never close the race window between SELECT and INSERT.

### 29.2. Locking Non-Existent Rows Is Not Portable

If SELECT finds no row, there is no existing row to attach `PESSIMISTIC_WRITE` to. Some databases have specialized gap/key-range locking; never assume a JPA lock on an empty query prevents all concurrent inserts.

### 29.3. Database UNIQUE/PRIMARY KEY Is the Final Arbiter

Even when a precheck passes, INSERT can fail from a concurrent conflict. Services must handle that error cleanly.

### 29.4. Prechecks and Authorization

If an `existsBySku` query is not tenant-scoped, it can leak SKUs from other tenants. Always scope queries to the authorized context.

---

## 30. Idempotency: Duplicate Requests Differ from Duplicate Entities

A client sends a request to create a Product:

```json
{
  "sku": "BOOK-JPA",
  "name": "Learn Persistence"
}
```

The server commits the Product, yet the HTTP response is lost. The client retries. If the server generates a new Product ID each time, the duplicate request can hit the UNIQUE SKU constraint—or create two records if no constraint exists.

### 30.1. Idempotency Key

The client provides an operation key:

```text
Idempotency-Key: create-product-req-abc123
```

The server stores operation outcomes under an appropriate namespace, such as `(tenant_id, idempotency_key)`.

### 30.2. An Operation Outcome Table

```sql
CREATE TABLE idempotent_operation (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    operation_key VARCHAR(128) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    operation_status VARCHAR(32) NOT NULL,
    resource_id BIGINT,
    CONSTRAINT uk_operation_tenant_key
        UNIQUE (tenant_id, operation_key)
);
```

Names/fields are illustrative. A real system needs an appropriate transaction strategy, status lifecycle, and expiration policy.

### 30.3. First Attempt

```text
BEGIN
  Claim operation key atomically
  Validate authorized request
  INSERT Product
  Store resource_id/outcome
COMMIT
```

### 30.4. Retry Attempt

```text
Lookup operation key
  |
  +-- Completed + same payload:
  |      Return stored outcome
  |
  +-- Exists + different payload:
  |      Conflict: idempotency key reused
  |
  +-- In progress:
  |      Wait/poll/retry according to contract
  |
  +-- Does not exist:
         Claim key atomically, process
```

### 30.5. Protect Against Two Concurrent Requests with the Same Key

A `SELECT` check-then-insert also races. A UNIQUE key/atomic claim/lock must protect the operation row. In many databases, on a duplicate-key error the current transaction must roll back before reading the outcome in a fresh transaction.

### 30.6. A Unique Business Key Is Not Always an Idempotency Key

Two customers may submit two distinct requests with the same SKU; that is a conflict, not a replay of the same operation. Never return the earlier success solely because the SKU collided.

---

## 31. Upsert Is a Contract, Not a Default Error-Recovery Shortcut

Upsert means:

> If the key does not exist yet, INSERT; if it already exists, UPDATE or DO NOTHING according to a pre-defined rule.

Database-specific SQL may be used, e.g., PostgreSQL:

```sql
INSERT INTO catalog_product (
    product_id, tenant_id, sku, product_name, row_version
)
VALUES (
    :id, :tenant, :sku, :name, 0
)
ON CONFLICT (product_id)
DO NOTHING;
```

This is **PostgreSQL SQL**, not portable JPQL.

### 31.1. Conflict Target Must Match the Business Key

`ON CONFLICT(product_id)` handles PK conflicts. If business logic wants to upsert by `(tenant_id, sku)`, specify that conflict target with a matching unique index/constraint.

### 31.2. DO NOTHING Does Not Mean "Created"

If the row already existed, `DO NOTHING` performs no INSERT. The service must inspect affected rows / RETURNING and report the true outcome—do not blindly report newly Created.

### 31.3. DO UPDATE Can Overwrite Data

`ON CONFLICT ... DO UPDATE` is a **real update**, requiring authorization, an expected version/merge policy, auditing, and a concurrency contract. Never use it merely to silence duplicate-key exceptions.

### 31.4. Upsert Bypasses Entity Callbacks When Using Native SQL

Raw upserts do not trigger JPA entity lifecycle callbacks, Bean Validation, dirty checking, or entity-level version management. Handle those explicitly and avoid stale persistence context/L2 caches.

### 31.5. Portability

MySQL/MariaDB, SQL Server, and Oracle have different syntax/mechanisms like `ON DUPLICATE KEY` or `MERGE`, each with specific concurrency conditions. Do not paste PostgreSQL SQL into JPQL expecting it to run across all databases.

---

## 32. Races Between Two Transactions and Database Isolation

Suppose two transactions try to create the same `sku=BOOK-JPA`.

```text
A: BEGIN
A: SELECT sku=BOOK-JPA -> no rows

B: BEGIN
B: SELECT sku=BOOK-JPA -> no rows

A: INSERT sku=BOOK-JPA
B: INSERT sku=BOOK-JPA  [wait/conflict depending on DB]

A: COMMIT
B: UNIQUE violation / rollback
```

### 32.1. READ COMMITTED Does Not Prevent Check-Then-Insert Races

Each SELECT can be valid when it runs while lacking atomicity with the subsequent INSERT.

### 32.2. REPEATABLE READ Does Not Guarantee Table-Wide Uniqueness

Snapshot isolation can show both transactions that the row is absent, leaving the UNIQUE constraint to arbitrate concurrent INSERTs. Do not substitute isolation labels for database index constraints.

### 32.3. SERIALIZABLE May Require Retries

The database may abort a transaction on a serialization conflict. Retries must re-run **the entire transaction** in a fresh context; do not reuse the "SKU absent" conclusion from the old snapshot.

### 32.4. Unique Constraints Remain Necessary Even Under Strong Isolation

Defining a UNIQUE business key directly expresses the invariant and protects against JDBC writers, migrations, and other applications.

### 32.5. When No Clear Natural Unique Key Exists

The domain must define what constitutes "the same resource." Do not infer absolute duplicates based on similar titles/names or request timestamps.

---

## 33. Retrying: When to Do It and When Not To

| Cause | Retry same request? | Notes |
|---|---|---|
| Temporary ID generator collision from faulty deployment | Do not retry blindly | Fix generator/configuration, verify outcome |
| Client-assigned ID already taken | Usually no | Return conflict |
| Duplicate SKU business key | Do not auto-retry | User must pick another SKU or use upsert contract |
| Duplicate idempotency key, same payload | Do not repeat side effects | Return stored outcome |
| Duplicate idempotency key, different payload | No | Report key-reuse conflict |
| Deadlock/serialization failure | Possible, bounded | New transaction + backoff + re-evaluate |
| Connection lost before knowing commit outcome | Needs reconciliation | Never assume commit failed |
| Blank name validation | No | Invalid input; fix data |
| Missing FK | Not automatically | Check reference/authorization |
| DB maintenance lock timeout | Possible per policy | Do not drop concurrency protection |

### 33.1. Retry the Entire Unit of Work

Do not catch `EntityExistsException` and simply call `em.persist` again on the same failed entity/context. When a retry is valid, roll back the old attempt and construct a fresh one.

### 33.2. Retrying Duplicate PK with a New ID Can Duplicate Business Operations

If the first request committed while the response was lost, retrying with a new ID can create a second record. Determine the outcome via an idempotency key or business uniqueness before generating a new ID.

### 33.3. Backoff Does Not Fix Correctness

Waiting 500ms and retrying an INSERT with the same ID/UNIQUE key will still fail while the record exists. Retries must be reserved for transient causes, not arbitrary constraint violations.

---

## 34. Distinguishing Duplicate PK from Optimistic Lock Conflicts

Updating a stale entity:

```text
A: load Product#42 version=5
B: load Product#42 version=5
B: update name, commit version=6
A: update name based on version=5
   -> OptimisticLockException
```

This is not a duplicate create. A is attempting to write changes based on an outdated snapshot.

### 34.1. Do Not Catch OptimisticLockException and Blindly Merge

Merging stale detached state can overwrite B's update or keep conflicting. Reload and apply a business merge policy, or notify the client of a version conflict.

### 34.2. Duplicate Create Handling Differs from Stale Updates

| Operation | True nature of error |
|---|---|
| INSERT id=42 when id=42 already exists | Duplicate primary key / identity |
| INSERT id=43 when SKU is already taken | Unique business key |
| UPDATE id=42 with stale version | Optimistic concurrency |
| DELETE id=42 still referenced by FK | Referential integrity |
| INSERT order_line referencing non-existent customer | Foreign key violation |

### 34.3. @Version Does Not Replace UNIQUE

Two new entities each starting at version 0 can still share the same SKU; only DB UNIQUE blocks that conflict.

---

## 35. Saving DTOs: Avoid Unintentionally Copying Primary Keys

A dangerous mapper:

```java
public CatalogProduct toEntity(CreateProductRequest dto) {
    return new CatalogProduct(
        dto.id(),
        dto.tenantId(),
        dto.sku(),
        dto.name()
    );
}
```

If the create endpoint is supposed to assign IDs server-side, a client could pass an old ID and trigger duplicates or attempt overwrites.

### 35.1. Separate Create and Update Request DTOs

```java
public record CreateProductRequest(
    String sku,
    String name
) { }

public record RenameProductRequest(
    String name,
    Long expectedVersion
) { }
```

Create requests omit the ID when the server owns ID allocation.

### 35.2. Tenant Is Determined Server-Side

```java
String tenantId = currentUser.authorizedTenantId();
```

Never trust a client-supplied `tenantId` for primary or scoped business keys.

### 35.3. Updates Always Load the Authorized Entity First

```java
CatalogProduct product = em.createQuery(
    """
    select p
    from CatalogProduct p
    where p.id = :id
      and p.tenantId = :tenant
    """,
    CatalogProduct.class
)
.setParameter("id", id)
.setParameter("tenant", tenantId)
.getSingleResult();

product.rename(request.name());
```

### 35.4. Do Not Merge Entire JSON Objects to Resolve IDs

The API layer should control editable fields, authorization, and optimistic concurrency; `merge` is not a mass-assignment guard.

---

## 36. Multiple Entities in One Transaction: Whole Transaction Rolls Back

A checkout transaction:

```text
BEGIN
  INSERT SalesOrder
  INSERT OrderLine 1
  INSERT OrderLine 2  <-- PK collision
  INSERT OutboxEvent
COMMIT
```

If OrderLine 2 triggers a duplicate PK and the transaction rolls back, **SalesOrder, OrderLine 1, and OutboxEvent** in the same database transaction are not committed either.

### 36.1. Do Not Try to "Keep the Successful Part" in a Broken Transaction

If the business requires partial success (such as importing independent rows), design separate transactions, batch boundaries, and validation policies upfront rather than catching exceptions and trying to commit remaining pieces ad hoc.

### 36.2. External Side Effects Do Not Roll Back

If an email was sent right after inserting OrderLine 1, a DB rollback does not unsend the email. Use an outbox or after-commit execution per durability requirements.

### 36.3. Idempotent Rerun After Failure

If the transaction definitely rolled back, you can build a new attempt. If the commit outcome is **unknown** due to connection loss, reconcile before retrying.

---

## 37. Unknown Commit Outcome: The Hardest Scenario

Suppose:

```text
Application:
  send COMMIT to DB
  network connection dies
  application cannot receive acknowledgment

Database:
  COMMIT may already have succeeded
  OR transaction may not have committed
```

The application cannot deduce from a connection error that the transaction definitely rolled back.

### 37.1. Retrying with a New Key Risks Duplicates

If the first attempt committed, the second attempt creates a new resource and can duplicate side effects.

### 37.2. Design to Investigate Outcomes

- Client-supplied idempotency key backed by a unique constraint.
- Server-generated operation ID with a persisted outcome.
- Business keys / ledger entries with uniqueness.
- Reconciliation queries in a **new transaction/context** within authorized scope.
- Outbox/event IDs to prevent duplicate consumer processing.

### 37.3. Do Not Claim Exactly-Once Merely Because of @Transactional

Database transactions guarantee atomic writes **inside the database**. HTTP delivery, external payments, and message publishing do not automatically join JPA transactions.

### 37.4. Design Responses for Uncertain States

Use accepted/pending/reconcile outcomes depending on the API; avoid automatically returning Created without authoritative confirmation.

---

## 38. Database Constraints with Soft Delete

A Product table has `deleted_at`. The business wants SKUs to be unique only among active rows.

If the constraint is:

```sql
UNIQUE (tenant_id, sku)
```

then a soft-deleted Product still occupies the SKU, blocking recreation.

### 38.1. Define the True Business Rule

- Is SKU permanently unique within the tenant?
- Or unique only among active products?
- Is reviving a deleted Product allowed?
- Does auditing forbid reusing SKUs?

### 38.2. Partial Unique Indexes Are Database-Specific

PostgreSQL example:

```sql
CREATE UNIQUE INDEX uk_product_active_tenant_sku
ON catalog_product(tenant_id, sku)
WHERE deleted_at IS NULL;
```

This is not a portable `@UniqueConstraint` mapping and does not run identically across all DBs. Manage it via migrations and vendor-specific schema definitions.

### 38.3. Soft Delete and JPA Identity

Soft-deleting keeps the row ID; creating a new Product with the same **ID** still violates the PK even when active uniqueness allows reusing the SKU.

### 38.4. Default Filters Do Not Alter DB Uniqueness

An ORM filter querying only active rows does not turn a global PK/unique index into partial uniqueness. If `existsBySku` skips deleted rows while a database unique constraint still blocks them, the application will fail after the precheck.

---

## 39. Multi-Tenancy and Duplicate Key Classification

Distinguish:

- Global primary key.
- Tenant-scoped natural key.
- Tenant-scoped idempotency key.
- Composite primary key containing tenant.
- Resource visibility and authorization.

### 39.1. Do Not Query Table-Wide After a Duplicate and Leak Another Tenant's Resource

If a conflict occurs on a global ID, the handler must not return the owning tenant or email of the existing record unless policy permits.

### 39.2. Scope Unique Keys Properly

`UNIQUE(tenant_id, sku)` differs from `UNIQUE(sku)`. If each shop is allowed to use the same SKU, a global unique constraint creates unnecessary conflicts.

### 39.3. TenantId on an Entity Does Not Enforce Authorization by Itself

`@Column(nullable=false) tenantId` only requires a value; it does not verify the current user has permission to write that row.

### 39.4. Database-per-Tenant

Two rows sharing the same ID across two databases can be valid. Cache keys, `EntityManagerFactory`, and connection routing must maintain strict tenant isolation.

---

## 40. Bulk/Native INSERT and the JPA Identity Map

Native SQL:

```java
em.createNativeQuery(
    """
    INSERT INTO catalog_product(
        product_id, tenant_id, sku, product_name, row_version
    ) VALUES (:id, :tenant, :sku, :name, 0)
    """
)
.setParameter("id", 42L)
.setParameter("tenant", "shop-a")
.setParameter("sku", "BOOK-JPA")
.setParameter("name", "Persistence")
.executeUpdate();
```

This performs an SQL INSERT inside the database transaction, yet **does not create a corresponding managed `CatalogProduct` instance** in L1.

### 40.1. Same Transaction Can Self-Collide

If you called `em.persist(new CatalogProduct(42...))` and also run a native INSERT for `id=42`, one or both statements can conflict depending on flush/SQL execution order. Avoid mixing entity persistence and native writes on the same table/ID without an explicit plan.

### 40.2. Native DML Bypasses the Entity Lifecycle

It does not automatically invoke `@PrePersist`, entity Bean Validation, entity cascades, or object-lifecycle managed versioning.

### 40.3. Persistence Context Can Become Stale

If native SQL updates an existing row, the managed entity in L1 does not auto-refresh. Refresh, clear, or use a new context intentionally, avoiding `clear` when unflushed changes exist.

### 40.4. Database Constraints Still Block Duplicates

Native INSERTs cannot bypass valid PRIMARY KEY/UNIQUE constraints simply because they bypass JPA.

---

## 41. Observing Errors in Production: What to Log?

When a duplicate exception occurs, emit structured logs/metrics:

- Operation type: `CREATE_PRODUCT`, `CREATE_ORDER`, `IMPORT_LINE`.
- Request correlation ID.
- Idempotency key fingerprint (do not log raw secrets).
- Tenant identifier per security policy.
- Entity type and key category (PK vs. business unique).
- Constraint name if provided by driver/provider.
- SQLState and vendor error code.
- Summarized exception class/cause chain.
- Transaction attempt ID.
- Database instance/region (per security policy).
- Provider/framework version.
- Error rate over time.

### 41.1. Do Not Log Raw JDBC SQL Parameters Indiscriminately

An SKU may be non-sensitive, yet payloads with PII, tokens, or payment references can leak through exception messages or bind logs. Redact/mask per policy.

### 41.2. Categorize Metrics

`product_create_duplicate_sku_total` and `product_create_duplicate_pk_total` should be separate metrics; one may reflect expected user conflicts, while the other signals a generator issue.

### 41.3. Alert on Anomalies

- Unexpected spike in PK collisions on generated IDs.
- Sudden jump in duplicate SKU rates after a bulk import.
- Rise in constraint-driven transaction rollbacks after a deployment.
- Sequence cache/allocator mismatches.
- API 409 spikes paired with retry storms.

### 41.4. Exception Count Does Not Equal Duplicate Rows Created

Database constraints prevent duplicate rows; metrics measure failed attempts, not duplicated committed rows.

---

## 42. Branching Diagnostic Workflow

```text
Error during create?
       |
       v
Is it truly EntityExistsException?
       |
       +-- Yes:
       |    check identity in L1,
       |    new/managed/detached state,
       |    cascading persist, and assigned ID.
       |
       +-- No / provider wrapper:
            inspect nested cause:
            PK / UNIQUE / FK / CHECK / network?
                  |
                  +-- PK:
                  |    assigned ID?
                  |    generator/sequence drift?
                  |    repeated persist/cascade?
                  |
                  +-- UNIQUE business key:
                  |    tenant/scope right?
                  |    idempotent retry or new conflict?
                  |
                  +-- FK:
                  |    does referenced entity exist?
                  |    relationship mapping accurate?
                  |
                  +-- Optimistic version:
                  |    this is a stale update, not a duplicate INSERT
                  |
                  +-- Unknown:
                       preserve technical error,
                       investigate instead of assigning 409.
       |
       v
Roll back failed attempt
       |
       v
Open new context/transaction if reconciliation is needed
       |
       v
Return conflict / idempotent outcome / retryable failure
```

### 42.1. Specific Diagnostic Questions

1. Is the operation `persist` or `merge`?
2. Does the entity use `@GeneratedValue`?
3. Is the object new, detached, or managed?
4. Are two Java objects with the same ID being cascaded into the context?
5. Did the DB already have that PK before the request?
6. Which exact constraint was violated?
7. Did the error surface at persist, flush, or commit?
8. Is the transaction rollback-only?
9. Did a sequence ID drift because of imports/manual inserts?
10. Is this an idempotent retry of the same operation?
11. Does the SKU/business key have the right tenant scope?
12. Did an external step already run before commit?

---

## 43. Test 1: Identity Collision Inside the Same Persistence Context

JUnit-style example:

```java
@Test
void rejectsTwoDifferentEntitiesWithSameAssignedId() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        assertThrows(
            RuntimeException.class,
            () -> {
                em.persist(new CatalogProduct(
                    42L, "shop-a", "BOOK-1", "First"
                ));

                em.persist(new CatalogProduct(
                    42L, "shop-a", "BOOK-2", "Second"
                ));

                em.flush();
            }
        );
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }
}
```

### 43.1. Why Assert RuntimeException Rather Than Always EntityExistsException?

Depending on the JPA provider and timing, it could be `EntityExistsException`, a provider persistence exception, or a database constraint exception. In stack-specific contract tests, assert the exact class once verified against the provider.

### 43.2. Ensure the DB Fixture Does Not Pre-Collide

Use an isolated test database and dedicated ID; if row 42 already exists from a fixture, the test checks a DB duplicate rather than a pure L1 conflict.

### 43.3. Do Not Check Only the Exception Class

After rollback, verify no row was committed from this attempt.

### 43.4. Essence of the Test

Use **two distinct Java object instances** with the same assigned ID inside **one EntityManager**. Calling `persist` twice on the same instance tests a different case.

---

## 44. Test 2: Duplicate Primary Key from the Database

Setup:

```text
Tx setup:
  INSERT Product#42
  COMMIT
```

Then open a fresh EM:

```java
@Test
void databaseRejectsExistingPrimaryKey() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        assertThrows(
            RuntimeException.class,
            () -> {
                em.persist(new CatalogProduct(
                    42L,
                    "shop-a",
                    "BOOK-OTHER",
                    "Duplicate PK"
                ));

                em.flush();
            }
        );
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }
}
```

### 44.1. L1 Does Not Hold Product#42 at Test Start

Thus, the test simulates a DB PK conflict rather than an already-managed instance.

### 44.2. Providers May SELECT/Check Early

Some providers/strategies detect existence before the SQL INSERT. Regardless, the test asserts the expected invariant: no two committed rows with the same primary key.

### 44.3. Do Not Assume the Error Always Happens at `em.flush`

Wrap `persist + flush` in the same lambda to cover timing variations. If the database uses deferred constraints reporting only at commit, extend the test scope to commit/catch accordingly.

---

## 45. Test 3: UNIQUE Natural Key

Setup:

```text
Product#42 tenant=shop-a sku=BOOK-JPA
```

Test adding:

```text
Product#43 tenant=shop-a sku=BOOK-JPA
```

Expected: DB UNIQUE `uk_product_tenant_sku` rejects it. After rollback, the row count for that tenant/sku remains 1.

### 45.1. Test Same SKU in a Different Tenant

```text
Product#44 tenant=shop-b sku=BOOK-JPA
```

Expected: succeeds if the UNIQUE business key is truly `(tenant_id, sku)` and no other constraint forbids it.

### 45.2. Test on the Real Schema

The `@UniqueConstraint` annotation does not prove production migrations created the constraint; inspect schema/migrations or run a real DB integration test.

### 45.3. Test Soft Delete If Used

If business rules allow reusing a deleted row's SKU, verify partial unique index semantics on the target database.

---

## 46. Test 4: Two Transactions Concurrently Creating the Same SKU

Scenario:

```text
Initial database:
  no row with (shop-a, BOOK-JPA)

Thread A / EM_A                    Thread B / EM_B
---------------------------------------------------------
BEGIN                              BEGIN
query sku absent                   query sku absent
INSERT sku=BOOK-JPA                INSERT sku=BOOK-JPA
COMMIT                              COMMIT/constraint failure
---------------------------------------------------------
Expected DB outcome:
  exactly one committed row
```

### 46.1. Two Independent EntityManagers

Never share the same `EntityManager` across threads. Each thread owns its own context and transaction.

### 46.2. Synchronization

Use `CountDownLatch`/`CyclicBarrier` so both readers complete the precheck before either INSERT, avoiding timing luck. Add timeouts so tests never hang indefinitely.

### 46.3. Do Not Rely on Thread.sleep

`Thread.sleep(100)` does not guarantee two transactions interleave as intended. CI scheduling differs from local machines.

### 46.4. Test Should Not Require "B Always Loses"

Commit order is non-deterministic; either A or B can win. Assert **exactly one success** and **exactly one duplicate/conflict outcome**, rather than asserting a fixed winning thread.

### 46.5. Verify with a Fresh Transaction After Both Finish

Use `EM_C` to read row counts and business values from the committed DB, never detached objects from failed transactions.

---

## 47. Test 5: Idempotent Replay After Lost Response

Prepare a request key `REQ-123`.

1. Request 1 uses this key, creates Product, and commits.
2. Simulate the HTTP response failing to reach the client.
3. Request 2 resends the same key and same payload.
4. The service must return the stored resource ID/outcome.
5. The DB contains only one corresponding Product.
6. No duplicate outbox events or payment effects come from the replay.

### 47.1. Same Key, Different Payload

Request 3 uses `REQ-123` with a different name or SKU. Expected: idempotency conflict, without silently updating the first Product.

### 47.2. Two Concurrent Threads with the Same Key

Test the unique operation key / atomic claim to prevent two concurrent requests from executing side effects before one fails.

### 47.3. Unknown Transaction Outcome

Simulate a connection failure at commit time if your test harness supports it. Recovery must look up the outcome by key instead of immediately creating a new resource.

---

## 48. Test 6: Duplicates Inside Cascades

Setup: Customer with ID 42 already exists.

Create an Order referencing **`new Customer(42)`** with cascade persist on `@ManyToOne`.

Expected: detached/identity/PK collision may occur. After fixing the mapping and using a managed Customer reference, Order insertion succeeds without creating a new Customer.

### 48.1. Test Both Sides

Verify the `Order.customer` FK points to real `Customer#42`, not just the Java object reference.

### 48.2. Test Not Cascading REMOVE onto Reference Entities

Deleting an Order must not delete a shared Customer unless allowed by the domain.

### 48.3. Test @MapsId

Create two dependent entities with the same parent ID and verify duplicate primary keys are prevented.

---

## 49. Debugging Checklist for a Real Incident

When `"EntityExistsException"` appears in production logs:

- [ ] Preserve correlation ID and traceable stack trace.
- [ ] Identify the exact exception class, not just its short name.
- [ ] Inspect nested causes, SQLState, and vendor codes if available.
- [ ] Record the constraint name and entity/table safely.
- [ ] Identify the JPA provider and version.
- [ ] Determine where the error occurred: persist, flush, or commit.
- [ ] Confirm the method executed through a real transaction proxy.
- [ ] Verify whether the transaction rolled back or became rollback-only.
- [ ] Never reuse the failed EntityManager as a clean context.
- [ ] Cross-check assigned IDs vs. generated IDs.
- [ ] Check whether that PK row already existed in the DB before the attempt.
- [ ] Check natural key uniqueness and tenant scope.
- [ ] Inspect cascade graphs for duplicate-ID objects.
- [ ] Check DTO mappers, `merge`, and Spring Data `save` `isNew` behavior.
- [ ] Check sequences/identities after imports and migrations.
- [ ] Check whether external JDBC/native writers exist.
- [ ] Inspect idempotency keys, request hashes, and previous outcomes.
- [ ] Check for network commit ambiguity.
- [ ] Keep raw SQL/PII details out of API responses.
- [ ] Write the smallest reproducible regression test on the target DB.

---

## 50. Common Anti-Patterns

### 50.1. Catch EntityExistsException and Continue to Commit

The transaction may already be rollback-only; end the attempt according to its true state.

### 50.2. Use `em.clear` to "Erase the Conflict"

`clear` only detaches managed objects; the DB PK remains.

### 50.3. Retry INSERT with the Same ID Infinitely

If the ID is already committed, retrying fixes nothing and creates load.

### 50.4. Use `merge` as "Insert If Absent" Without an Update Policy

Can overwrite someone else's row instead of reporting a conflict.

### 50.5. Treat Spring Data `save` as a Create-Only Guarantee

`save` can pick `persist` or `merge`; understand `isNew` detection.

### 50.6. Compute `MAX(id)+1` Across Multiple Nodes

Races produce duplicate IDs.

### 50.7. Use `@Version` Instead of DB UNIQUE

Optimistic locking does not guard concurrent INSERTs sharing a business key.

### 50.8. Rely Only on `existsBySku` Before Insert

Check-then-insert races.

### 50.9. Skip Creating UNIQUE Constraints in Migrations

`@UniqueConstraint` annotations may do nothing when production schemas are managed independently.

### 50.10. Confuse `jakarta.validation.ConstraintViolationException` with Hibernate's SQL Exception

They address two completely different kinds of constraints.

### 50.11. Map Every PersistenceException to 409

Can disguise database outages and programming errors.

### 50.12. Assume Every PK Conflict Is an HTTP Retry from the Same User

It could be a broken ID generator, an import, or a different operation.

### 50.13. Assume UUIDs Eliminate the Need for UNIQUE

Business keys can still collide, and UUIDs can be reused due to bugs.

### 50.14. Use `getReference` to Verify Existence and Permissions

References do not necessarily SELECT or authorize beforehand.

### 50.15. Cascade PERSIST on Shared Reference Entities

May attempt to re-INSERT existing Customer/Country/Product records.

### 50.16. Send Notifications Before Commit

Transaction rollback does not recall sent emails or push notifications.

### 50.17. Retry After Connection Loss Without Reconciling

The commit may have succeeded; risk of double creation.

### 50.18. Let Clients Supply Tenant and ID Unchecked

Risks data exposure or cross-tenant conflicts.

### 50.19. Return Full SQL Errors to Clients

Can expose table names, values, or PII.

### 50.20. Test Duplicates Only by Calling `persist` Twice on One Object

Does not simulate two distinct objects or database collisions.

### 50.21. Test on H2 and Assume Identical Exception Behavior Everywhere

SQLStates, constraint timing, and provider translation differ.

### 50.22. Skip Checking DB Outcome After an Exception Test

Tests asserting only exceptions can miss partially committed transactions or broken fixtures.

### 50.23. Use Native UPSERT While Ignoring Entity State/Cache

Bypasses callbacks and can leave managed entities stale.

### 50.24. Treat a Populated Generated ID as Proof of Commit

Sequences can allocate IDs before INSERT; IDENTITY inserts can still roll back.

### 50.25. Ignore Sequence Allocation When Fixing Generators

Can issue overlapping IDs across nodes/pooled ranges.

### 50.26. Treat FK Violations as Duplicate Entity Errors

A missing referenced row is a different integrity issue requiring different handling.

### 50.27. Fail to Separate Hard-Delete and Soft-Delete Uniqueness

Deleted rows may still occupy natural keys under a global constraint.

### 50.28. Share One EntityManager Across Threads

JPA `EntityManager` has no thread-safe contract for concurrent use.

### 50.29. Fail to Roll Back After a Failed Flush

Leaves the transaction aborted and triggers cascading errors.

### 50.30. Fail to Handle Idempotency Key Reuse with a Different Payload

May replay an old outcome for a non-equivalent operation.

---

## 51. Quick Decision Table

| Symptom | Likely cause | Handling |
|---|---|---|
| Two distinct new objects with same ID in one EM | L1 identity collision | Do not persist twice; resolve instance/ID |
| One new object ID already exists in DB | Duplicate PK | Roll back; return create conflict or fix ID source |
| Generated IDs keep colliding after import | Sequence/identity drift | Inspect sequence, migrations, pooling |
| Two different IDs sharing the same SKU | UNIQUE business key | Roll back; apply conflict/idempotency policy |
| Detached Customer cascade-persisted | Wrong cascade/reference modeling | Load/reference existing Customer, fix cascade |
| Merging old entity gets optimistic conflict | Stale update | Reload/re-evaluate or return conflict response |
| HTTP retry after lost response | Unknown commit outcome | Reconcile via idempotency key |
| PostgreSQL SQLState 23505 | UNIQUE/PK conflict | Identify which constraint |
| Spring Data `save` causes "mysterious update" | `save` used `merge` | Check `isNew` policy, create/update intent |
| JPQL bulk/native write causes diverging state | Bypassed entity lifecycle | Context/cache/version strategy |
| Duplicate FK/shared PK child | `@MapsId`/composite identity collision | Define child lifecycle/upsert semantics |
| Business requires upsert | Explicit insert-or-update semantics | Native atomic upsert / service policy |
| Lock timeout/deadlock | Contention, not duplicate | Bounded retry in new transaction if appropriate |

---

## 52. Guided Practice Exercises

### Exercise 1 — Two Java Objects

Two `Product` objects have ID 42, yet `a != b`. Do they share the same persistent identity?

**Hint:** Yes, when they share the same JPA entity type and PK in the same model.

### Exercise 2 — Calling find Twice

`em.find(Product.class, 42L)` is called twice in the same context.

**Answer:** Can return the same managed instance from L1.

### Exercise 3 — Persisting the Same Instance

Calling `em.persist(p)` twice on the same already-managed object.

**Hint:** Does not mean two INSERTs.

### Exercise 4 — Persisting Two Instances

`p1.id=42` and `p2.id=42`, both new objects in the same EM.

**Hint:** Identity collision, may be detected at persist or flush.

### Exercise 5 — Database PK

The DB already has `Product#42`; a fresh EM calls persist on `Product#42`.

**Hint:** DB PK rejects if INSERT executes; the exception may be wrapped.

### Exercise 6 — Natural Key

`Product#42` and `Product#43` share the same SKU within a tenant.

**Hint:** Not a PK conflict, yet `UNIQUE(tenant_id, sku)` can be violated.

### Exercise 7 — Exception Timing

`persist` returns normally; `commit` throws an error.

**Hint:** `persist` does not guarantee INSERT or commit completed.

### Exercise 8 — EntityExistsException vs. PersistenceException

Must a duplicate PK always throw `EntityExistsException`?

**Answer:** No; it may be a provider/JDBC/other `PersistenceException`.

### Exercise 9 — SQLState

PostgreSQL reports `23505`.

**Hint:** Distinguish PK vs. UNIQUE business key using the constraint name; do not rely solely on SQLState.

### Exercise 10 — Bean Validation Exception

Is `jakarta.validation.ConstraintViolationException` an SQL duplicate exception?

**Answer:** No; it is a bean constraint violation.

### Exercise 11 — Assigned ID

A new Product has `id=9001`, not yet in the DB.

**Hint:** Having an ID does not mean the entity is detached; `persist` can be the right intent.

### Exercise 12 — Generated ID

Entity uses `@GeneratedValue`, yet controller manually sets ID 42.

**Hint:** Never let clients interfere with generators; fix request mapping.

### Exercise 13 — MAX(id)+1

Two requests both read max=100.

**Hint:** Both can pick 101; use a safe sequence/generator.

### Exercise 14 — Sequence Drift

DB has max ID 5000 while sequence sits at 100.

**Hint:** Inspect mapping/sequence/pooling and fix via a maintenance plan.

### Exercise 15 — UUID

Two requests have the same SKU but different UUIDs.

**Hint:** Still a duplicate business key; UUIDs do not replace UNIQUE.

### Exercise 16 — Composite PK

OrderLine has ID `(orderId=10, lineNo=1)`. Can two rows be created with the same key?

**Answer:** No, if the DB PK is created properly.

### Exercise 17 — @MapsId

Two OrderDetails for the same Order.

**Hint:** Shared primary key collision; define the one-to-one lifecycle.

### Exercise 18 — Cascade Persist Customer

A new Order references `new Customer(existingId)` with cascade PERSIST enabled.

**Hint:** May try to re-INSERT Customer; reference a managed Customer instead of persisting a shared entity.

### Exercise 19 — getReference

Does `em.getReference(Customer.class, id)` verify the DB row exists?

**Hint:** Not necessarily; FK or proxy access may detect it later.

### Exercise 20 — persist vs. merge

A create-only DTO hits a duplicate ID; should you automatically merge?

**Answer:** No, that can turn creation into an unauthorized update.

### Exercise 21 — Spring Data save

A new assigned ID is non-null; does `repository.save` use persist or merge?

**Hint:** Depends on `isNew` detection, mapping/version/`Persistable`; do not guess.

### Exercise 22 — saveAndFlush

Does `saveAndFlush` returning guarantee the transaction committed?

**Answer:** No.

### Exercise 23 — Flush

`em.flush` detects a duplicate; can you catch it and continue inside the same transaction?

**Hint:** Not by default; roll back the attempt.

### Exercise 24 — PostgreSQL Aborted Transaction

An INSERT causes a UNIQUE error inside a transaction.

**Hint:** The transaction typically enters an aborted state until rollback; fixing the Java object alone is not enough.

### Exercise 25 — @Transactional Commit Timing

Method body returns before the transaction manager commits.

**Hint:** Exceptions can surface outside any `try/catch` inside the method.

### Exercise 26 — Self-Invocation

Spring `this.createOnce` calls a `@Transactional` method.

**Hint:** Proxy advice may be bypassed.

### Exercise 27 — Race on existsBySku

A and B both see the SKU absent and INSERT concurrently.

**Hint:** The UNIQUE constraint arbitrates; one operation fails or waits.

### Exercise 28 — Locking a Non-Existent Row

Can JPA `PESSIMISTIC_WRITE` on an empty query portably guard all concurrent inserts?

**Answer:** No.

### Exercise 29 — Isolation

Does `READ COMMITTED` automatically make check-then-insert atomic?

**Answer:** No.

### Exercise 30 — Retrying PK Conflict

`ID=42` already exists; does continuously retrying `ID=42` help?

**Answer:** No, while the row still exists.

### Exercise 31 — Idempotent Replay

Same request key and same payload already committed.

**Hint:** Return the stored outcome without creating a new row.

### Exercise 32 — Key Reuse with Different Payload

Same idempotency key but a different SKU.

**Hint:** Conflict; do not treat as an equivalent replay.

### Exercise 33 — Lost Response

Connection drops right at commit; is rollback guaranteed?

**Answer:** No; reconciliation is needed.

### Exercise 34 — UPSERT

Does `ON CONFLICT DO NOTHING` mean a new resource was definitely created?

**Answer:** No; inspect affected count / RETURNING.

### Exercise 35 — Native Upsert

Does native SQL automatically invoke `@PrePersist` and Bean Validation?

**Hint:** Not via the entity lifecycle.

### Exercise 36 — @Version

Two transactions update the same entity from an old version.

**Hint:** Optimistic conflict differs from duplicate INSERT.

### Exercise 37 — Soft Delete

SKU sits on a deleted row while a global UNIQUE blocks reuse.

**Hint:** Business must choose uniqueness semantics; a DB partial unique index may fit if supported by the vendor.

### Exercise 38 — Multi-Tenant

Tenant B sends an ID of a Product belonging to tenant A.

**Hint:** Do not leak out-of-scope ownership metadata; authorize before updating/returning.

### Exercise 39 — Logging Errors

Should SQL duplicate messages containing constraints/values be returned to clients?

**Hint:** No; return safe domain codes/messages.

### Exercise 40 — Testing L1 Collision

Create two distinct Java objects with the same assigned ID in one EM.

**Hint:** Catch exceptions across `persist+flush`, roll back, and verify the DB.

### Exercise 41 — Testing DB PK

Persist `Product#42` in Tx1 and commit; Tx2 with a fresh EM persists `Product#42`.

**Hint:** Verify the DB constraint outcome rather than confusing it with L1.

### Exercise 42 — Testing Business UNIQUE

Two Products have different IDs yet the same `(tenant, sku)`.

**Hint:** Assert no two rows committed and classify the constraint.

### Exercise 43 — Concurrency Integration

Two threads concurrently create an SKU, using a barrier before INSERT.

**Hint:** Do not assume A always wins; assert exactly one committed row.

### Exercise 44 — Cascade Test

Create an Order with an existing Customer using `new Customer(id)` and cascade PERSIST.

**Hint:** Reproduce the failure, then fix using managed references / ownership design.

### Exercise 45 — Rollback Side Effects

OrderLine 2 hits a duplicate PK after OrderLine 1 was inserted in the same transaction.

**Hint:** The entire transaction rolls back, leaving zero partial rows.

### Exercise 46 — Version/Sequence After Import

A migration inserts explicit IDs and changes sequence allocation.

**Hint:** Test generated IDs on the target DB to avoid collisions before production deployment.

### Exercise 47 — API Create vs. Update

Client sends POST create with an already-existing ID.

**Hint:** Return conflict or idempotent outcome per contract, without updating automatically.

### Exercise 48 — DuplicateKeyException in Spring

Repository throws `DataIntegrityViolationException`.

**Hint:** Inspect nested causes/constraints rather than assuming every integrity error is a duplicate PK.

### Exercise 49 — Deferred Constraint

Flush passes, yet commit fails due to a constraint.

**Hint:** Consider the operation successful only after commit; do not emit external events prematurely.

### Exercise 50 — Designing an Incident Runbook

List 10 facts to collect when generated IDs repeatedly collide.

**Hint:** Entity, PK, constraint name, SQLState, generator type, sequence state, max DB ID, provider version, import history, allocation strategy, and transaction outcome.

---

## 53. Implementation Checklist

Before merging an entity-creation flow, verify:

- [ ] API is explicitly defined as create-only, update-only, upsert, or idempotent create.
- [ ] Entity has accurate primary key mapping and generator strategy.
- [ ] Clients cannot supply IDs when the server/DB owns IDs.
- [ ] `MAX(id)+1` is never used in concurrent environments.
- [ ] Assigned IDs have a clear allocator/authority.
- [ ] Sequences are verified for imports, increments, and allocation size.
- [ ] `@EmbeddedId` has proper equality and key allocation.
- [ ] `@MapsId` shared primary key lifecycles are understood.
- [ ] Shared reference entities are not unintentionally cascade-persisted.
- [ ] `merge` is not used blindly to fix duplicate creates.
- [ ] Spring Data `isNew` policy is understood and tested.
- [ ] Database PRIMARY KEY and UNIQUE business constraints are migrated.
- [ ] Uniqueness uses the right tenant and soft-delete scope.
- [ ] `exists` prechecks are treated solely as UX optimizations, not DB constraint substitutes.
- [ ] Exception handlers distinguish PK, UNIQUE, FK, Bean Validation, and optimistic conflicts.
- [ ] Error handling covers a boundary encompassing flush/commit timing.
- [ ] Transactions roll back after persistence failures.
- [ ] Failed persistence contexts are never reused.
- [ ] Retries use fresh transactions and re-evaluate state.
- [ ] Duplicate PK/UNIQUE violations are never retried blindly.
- [ ] Idempotency keys exist for replay-sensitive operations.
- [ ] Same idempotency key with a different payload is explicitly rejected.
- [ ] Reconciliation exists when commit outcomes are unknown.
- [ ] Emails/payments/events are never sent before commit without a compensation strategy.
- [ ] Structured logs/metrics exist without leaking SQL parameters or PII.
- [ ] Integration tests cover same-context collisions and database PK conflicts.
- [ ] Concurrency tests cover two EMs/transactions racing on a UNIQUE key.
- [ ] Tests cover generated IDs after data imports/restores.
- [ ] Tests verify rollback atomicity across multi-entity transactions.
- [ ] Tests verify tenant authorization and soft-delete uniqueness.
- [ ] An operational plan exists for duplicate spikes and sequence drift in production.

## 54. Quick Reference Table

| Question | Answer |
|---|---|
| Standard JPA identity-exists exception? | `jakarta.persistence.EntityExistsException` |
| Persist an already-managed entity? | Does not create a second entity |
| Two objects with same PK in L1? | Identity collision; provider may raise an error |
| PK already exists in database? | DB rejects INSERT; exception may be wrapped |
| Duplicate SKU with different PK? | UNIQUE business key violation |
| Error guaranteed at persist? | No; may occur at flush/commit |
| Does flush mean committed? | Not yet |
| Can you catch and continue the transaction? | No; roll back the failed attempt |
| Does `em.clear` remove PK conflicts? | No |
| Are `persist` and `merge` the same? | No |
| Is `merge` a safe upsert? | No; requires an explicit contract |
| Does Spring Data `save` always INSERT? | No; may call persist or merge |
| Does a populated `@GeneratedValue` ID prove commit? | No |
| Is `MAX(id)+1` safe for concurrent writes? | Unsafe |
| Sequence drifted after import? | Inspect DB sequence + provider allocation |
| Do UUIDs replace UNIQUE SKU? | No |
| Does `@Version` prevent duplicate INSERT? | No |
| Duplicate `@EmbeddedId`? | Composite PK conflict |
| `@MapsId` shared key? | Child shares PK derived from parent |
| Cascade persist on existing reference entity? | Can cause detached/duplicate errors |
| Does `getReference` verify existence? | Not necessarily |
| Does `existsBySku` prevent races? | No |
| Most critical DB constraints? | PRIMARY KEY / UNIQUE |
| PostgreSQL duplicate SQLSTATE? | Typically `23505` |
| Bean Validation exception? | `jakarta.validation.ConstraintViolationException` |
| Hibernate DB constraint exception? | `org.hibernate.exception.ConstraintViolationException` |
| Spring integrity translation? | `DataIntegrityViolationException` or subtype |
| Portable JPQL standard upsert? | No equivalent to native `ON CONFLICT` |
| Does `UPSERT DO NOTHING` create a row? | Not on conflict |
| HTTP duplicate create response? | 409 or idempotent outcome per contract |
| Retry duplicate key? | Never blindly retry |
| Retry deadlock/serialization? | Possible in a fresh transaction, bounded |
| Commit response lost? | Reconcile using idempotency/business key |
| Soft-delete uniqueness? | Design DB constraints per business scope |
| Multi-tenant duplicates? | Enforce tenant scope and authorization |
| Test L1 collision? | Two distinct objects with same PK in one EM |
| Test DB collision? | Commit row first, fresh EM inserts same PK |
| Test concurrent creates? | Two EMs/transactions, verify UNIQUE final count |
| Log constraint details? | Controlled logging without leaking PII/API internals |

## 55. Summary

1. **`EntityExistsException` relates to attempting to persist an entity whose persistent identity already exists**, yet not every duplicate PK/UNIQUE failure is guaranteed to surface as this exact exception class.
2. **Persistence context identity collisions** and **database primary-key conflicts** are distinct scenarios: one can be caught in L1, while the other is enforced by the DB on write.
3. **UNIQUE business key conflicts do not equal primary key conflicts**. Two entities with different IDs can still collide on an SKU within the same tenant.
4. **`persist` is for new entities**, whereas `merge` copies detached/new state into a managed instance under a different contract; never arbitrarily turn create conflicts into updates.
5. **Exceptions can appear at persist, flush, or commit**. Only consider creation successful after commit succeeds.
6. **Roll back failed attempts after persistence failures** and use a fresh transaction/context when reconciling or retrying; `em.clear()` does not fix database conflicts.
7. **Database PRIMARY KEY/UNIQUE constraints are the final line of defense**, protecting against concurrent requests, native SQL, batch jobs, and external writers.
8. **Never use `MAX(id)+1` or blind retries** to resolve duplicates; collisions on generated IDs require investigating sequences, identities, imports, or allocators.
9. **Cascading persist, `@MapsId`, composite keys, and Spring Data `save` state detection** are non-obvious sources of duplicates.
10. **`@Version` handles stale updates and does not replace uniqueness constraints**.
11. **Idempotency keys resolve replays of the same business operation**, unlike an SKU/ID that coincidentally already exists.
12. **Unknown commit outcomes caused by connection failures must be reconciled** before creating new resources or emitting side effects.
13. **Classify exceptions based on causes and constraints**, rather than catching all persistence errors and returning 409.
14. **Test both same-context and cross-transaction scenarios** on the target database/provider, verifying database state after rollback/commit.

**Conclusion:** Handling `EntityExistsException` properly is not as simple as wrapping `em.persist` in a `try/catch`. You must distinguish **an identity already managed**, **a primary key already present in the database**, **a duplicate business key**, and **a replayed request**. By modeling explicit create/update/idempotency contracts, enforcing PRIMARY KEY/UNIQUE constraints in the database, controlling transaction rollbacks, and recovering with fresh attempts backed by reconciliation, systems can accurately reject duplicates without accidentally overwriting data or executing business operations twice.
