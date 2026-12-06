# Testing Composite Keys, Inheritance, and Value Objects in JPA

An entity with only a `Long id` primary key, no inheritance, and simple string/number fields is relatively easy to test. Once a model grows to include **composite keys**, **entity inheritance**, or **value objects**, a test that merely calls `em.persist(entity)` and checks `entity.getId()` is usually insufficient to catch critical bugs:

- Two distinct entities are treated as having the same identity because `equals()/hashCode()` on a composite key is broken.
- A composite key reads back fine in the same persistence context yet fails after closing and opening a fresh context.
- `@MapsId` stores a foreign key different from the primary key component expected by the model.
- A subclass saves successfully, yet a JPQL polymorphic query returns missing records.
- `@Inheritance(strategy = JOINED)` creates subtype tables, yet the joined table lacks proper data.
- An `@Embeddable` used in two places maps to duplicate column names due to missing `@AttributeOverride`.
- Updates to a value object fail to write to the database as expected.
- `@ElementCollection` works on initial read yet leaves missing or extra rows after updates.
- A test passes through JPA's first-level cache and accidentally **never checks the database**.

These issues may only surface at **flush**, when the EntityManager is **cleared**, at **commit**, during polymorphic queries, or when using a schema/driver different from an in-memory test database.

This lesson belongs to the **JPA Testing** chapter of the *Data Persistence Relational Access ORM JPA* module. We will build reproducible test cases—from plain-Java unit tests to integration tests running on a production-like DBMS—while distinguishing behavior specified by the JPA standard from parts dependent on Hibernate, Spring Data JPA, or database dialects.

> **Guiding principle:** Good JPA tests do more than prove "the entity object holds the right values." They must prove **persistent identity is right**, **mappings to tables/columns are right**, **reloading in a fresh persistence context works**, and **business invariants hold across flush/commit and concurrent transactions**.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Design unit tests for `@Embeddable` composite keys with stable `equals`/`hashCode`.
2. Write integration tests for `@EmbeddedId`, `@IdClass`, and derived keys via `@MapsId`.
3. Distinguish Java object identity, JPA persistent identity, and database primary key constraints.
4. Verify composite key uniqueness across all key components.
5. Verify relationships holding composite foreign keys and `@JoinColumns` mappings.
6. Recognize errors from mutating a managed entity's key or choosing incompatible generated ID strategies.
7. Test all three inheritance strategies: `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS`.
8. Write JPQL polymorphic queries using root classes, `TYPE`, and `TREAT` where supported.
9. Distinguish `@MappedSuperclass` from entity inheritance.
10. Verify `@Embeddable`/`@Embedded`, `@AttributeOverride`, and nested value objects.
11. Verify persistence semantics of `@ElementCollection` and `AttributeConverter`.
12. Design test suites covering nulls, embedded replacement, collection updates, and immutable value patterns.
13. Use `flush`, `clear`, transaction boundaries, and fresh EntityManagers to verify real data.
14. Choose Testcontainers / schema migrations instead of relying solely on H2 when verifying dialect/schema behavior.
15. Maintain test isolation, inspect SQL, assert PK/FK/UNIQUE constraints, and test concurrency.
16. Build a test matrix balancing correctness, mapping portability, performance, and regression protection.

## 2. Three Testing Layers to Combine

| Layer | What is verified? | Database needed? |
|---|---|---|
| Plain Java unit test | Composite key equality/hashing; value-object validation/equality; domain invariants | No |
| JPA integration test | Mapping annotations, generated SQL, flush/clear, persistence context, JPQL, schema | Yes |
| Database integration/concurrency test | PK/FK/UNIQUE, isolation, generated IDs, index/schema portability, multi-transaction | Yes, preferably same target DB |

For instance, `StockId.equals()` is pure Java logic: a unit test needs no JPA. Conversely, unit testing `equals()` alone does not prove `@EmbeddedId` maps correctly to `PRIMARY KEY(tenant_id,sku)`.

### 2.1. Why Mocking EntityManager Is Insufficient

A mock can verify `em.persist(stock)` was invoked, yet creates no tables, emits no SQL, validates no composite keys, raises no database FK errors, and checks no JPQL polymorphism.

### 2.2. Why Testing Inside One Persistence Context Is Insufficient

Calling `em.find` right after `em.persist` lets the persistence context return the already-managed instance stored in the first-level cache, even before a complete SQL INSERT has executed.

### 2.3. Why Testing Only at Commit Can Be Hard to Diagnose

Commit can flush and fail late. Clear tests separate observation checkpoints: entity state, `flush`, `clear`, reload, commit, and fresh transactions when durability verification is needed.

---

## 3. Model Set Used in This Lesson

We use three independent model groups:

1. **Inventory:** `WarehouseStock` with composite key `StockId(tenantId, sku)`; `StockMovement` references that key.
2. **Payment:** `Payment` as the entity base class, `CardPayment` and `BankTransferPayment` as subclasses; comparing inheritance strategies.
3. **CustomerProfile:** contains two `PostalAddress` value objects; `OrderNote` or `CustomerProfile` holds an `@ElementCollection` of secondary values.

Diagram:

```text
StockId(tenantId, sku)              Payment (entity root)
          |                          /                \
          v                         /                  \
 WarehouseStock                  CardPayment     BankTransferPayment
          ^
          |
     StockMovement (@MapsId / composite FK)

CustomerProfile
    |
    +-- @Embedded billingAddress: PostalAddress
    +-- @Embedded shippingAddress: PostalAddress
    +-- @ElementCollection contacts: Set<ContactMethod>
```

These classes serve as independent model examples; there is no need to combine all of them into one production schema. SQL DDL snippets illustrate desired schemas and do not claim every JPA provider generates identical default column names or types.

---

# Part I — Composite Keys

## 4. What Is a Composite Key?

An entity with a composite key is identified by a **combination** of multiple attributes.

For example, the same SKU can repeat across different tenants:

| tenant_id | sku | quantity |
|---|---|---:|
| shop-a | BOOK-JPA | 50 |
| shop-b | BOOK-JPA | 12 |
| shop-a | BOOK-SPRING | 20 |

Logical primary key:

```sql
PRIMARY KEY (tenant_id, sku)
```

Having identical `sku` across two tenants is fine, yet two rows sharing `(tenant_id,sku)` cannot coexist.

### 4.1. A Composite Key Differs from a Normal Business UNIQUE Key

If an entity has `@Id Long id` and `UNIQUE(tenant_id,sku)`, JPA persistent identity remains `id`. With `@EmbeddedId StockId`, persistent identity itself is the two-part tuple.

### 4.2. Two Common Mapping Forms

- `@EmbeddedId`: a value object holding the entire key.
- `@IdClass`: ID fields declared directly on the entity; a separate ID class represents the key.

Both styles have trade-offs in JPQL, API models, and reusability. Do not mix them on the same entity without a valid reason and compliant mapping.

### 4.3. Keys Should Never Be Mutated Once an Entity Is Managed

Persistent identity must remain stable. Mutating `tenantId` or `sku` inside an ID object already managing an entity corrupts the identity map and produces unsupported/non-portable behavior.

---

## 5. Composite Key Entity with @EmbeddedId

ID type:

```java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class StockId implements Serializable {

    @Column(name = "tenant_id", nullable = false, length = 64)
    private String tenantId;

    @Column(name = "sku", nullable = false, length = 80)
    private String sku;

    protected StockId() {
        // JPA provider
    }

    public StockId(String tenantId, String sku) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Tenant required");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU required");
        }
        this.tenantId = tenantId;
        this.sku = sku;
    }

    public String getTenantId() { return tenantId; }
    public String getSku() { return sku; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof StockId other)) return false;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(sku, other.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, sku);
    }
}
```

Entity:

```java
package com.example.inventory;

import jakarta.persistence.*;

@Entity
@Table(name = "warehouse_stock")
public class WarehouseStock {

    @EmbeddedId
    private StockId id;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Version
    @Column(name = "row_version")
    private Long version;

    protected WarehouseStock() {}

    public WarehouseStock(StockId id, int quantity) {
        if (id == null) {
            throw new IllegalArgumentException("ID required");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }
        this.id = id;
        this.quantity = quantity;
    }

    public StockId getId() { return id; }
    public int getQuantity() { return quantity; }
    public Long getVersion() { return version; }

    public void replenish(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("Amount must be > 0");
        }
        quantity = Math.addExact(quantity, amount);
    }
}
```

### 5.1. Expected DDL

```sql
CREATE TABLE warehouse_stock (
    tenant_id VARCHAR(64) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    row_version BIGINT,
    CONSTRAINT pk_warehouse_stock PRIMARY KEY (tenant_id, sku)
);
```

In production, migration/schema authorities dictate the real DDL. `@Column(nullable=false)` does not replace verifying the composite PK is built accurately.

### 5.2. Why Must equals/hashCode Include Both Fields?

If only `sku` is used, `(shop-a,BOOK-JPA)` and `(shop-b,BOOK-JPA)` would falsely compare equal, breaking `HashSet`, `HashMap`, and ID-equality logic.

### 5.3. Immutability

`StockId` above exposes no public setters. JPA still needs to populate fields during hydration. Never modify fields via reflection or add setters to mutate keys on managed entities.

### 5.4. Serializable Rules

JPA ID classes must comply with serializability, equality, and constructor rules per applicable mappings/specs. That is why `StockId implements Serializable`, provides a protected no-arg constructor, and bases equality on all key components.

---

## 6. Unit Testing Composite Key Equality

JUnit 5:

```java
import org.junit.jupiter.api.Test;
import java.util.HashMap;
import static org.junit.jupiter.api.Assertions.*;

class StockIdTest {

    @Test
    void equalKeysHaveEqualHashCodes() {
        StockId a = new StockId("shop-a", "BOOK-JPA");
        StockId b = new StockId("shop-a", "BOOK-JPA");

        assertNotSame(a, b);
        assertEquals(a, b);
        assertEquals(a.hashCode(), b.hashCode());
    }

    @Test
    void allComponentsParticipateInEquality() {
        StockId a = new StockId("shop-a", "BOOK-JPA");
        StockId b = new StockId("shop-b", "BOOK-JPA");
        StockId c = new StockId("shop-a", "BOOK-SPRING");

        assertNotEquals(a, b);
        assertNotEquals(a, c);
    }

    @Test
    void usableAsHashMapKey() {
        var lookup = new HashMap<StockId, Integer>();
        lookup.put(new StockId("shop-a", "BOOK-JPA"), 50);

        assertEquals(
            50,
            lookup.get(new StockId("shop-a", "BOOK-JPA"))
        );
    }
}
```

### 6.1. Additional Tests to Include

- `equals(null)` returns `false`.
- Comparing against a different type returns `false`.
- `equals` is reflexive, symmetric, and transitive on valid inputs.
- Hash code does not change while the object serves as a `HashMap` key.
- SKU normalization (case/trim) is defined in the domain prior to constructing `StockId`.

### 6.2. Java Equality Differs from Database Collation Equality

If the DB uses a case-insensitive collation while Java `String.equals` is case-sensitive, `"book-jpa"` and `"BOOK-JPA"` may be treated as duplicates by the DB depending on configuration. **Design proper canonicalization or DB constraints**, rather than treating unit-test equality as proof of database uniqueness.

---

## 7. Basic Integration Test: persist → flush → clear → find

The single most important test:

```java
@Test
void embeddedIdSurvivesPersistenceContextClear() {
    StockId id = new StockId("shop-a", "BOOK-JPA");

    WarehouseStock stock = new WarehouseStock(id, 7);
    em.persist(stock);
    em.flush();
    em.clear();

    WarehouseStock reloaded =
        em.find(WarehouseStock.class, id);

    assertNotNull(reloaded);
    assertEquals(id, reloaded.getId());
    assertEquals(7, reloaded.getQuantity());
}
```

This snippet assumes an `EntityManager em` participating in a test transaction and a prepared schema.

### 7.1. Role of flush

`flush` synchronizes pending SQL with the database within the transaction. Constraints can generally be detected here, though deferred constraints may wait until commit.

### 7.2. Role of clear

`clear` removes managed instances from the persistence context. The subsequent `find` must traverse a loading path rather than returning the managed L1 object.

### 7.3. Flush + Clear Is Still Not Commit

If a test uses `@Transactional` and rolls back at the end, this test proves mapping readback inside the **same transaction**, not row durability after commit.

### 7.4. To Prove Durability

Run a transaction, commit, open another transaction/EntityManager, and query again. Do not treat in-transaction results as proof data committed.

---

## 8. Testing Lookup and JPQL with @EmbeddedId

JPQL traverses key component paths:

```java
List<WarehouseStock> found = em.createQuery(
    """
    select s
    from WarehouseStock s
    where s.id.tenantId = :tenant
      and s.id.sku = :sku
    """,
    WarehouseStock.class
)
.setParameter("tenant", "shop-a")
.setParameter("sku", "BOOK-JPA")
.getResultList();
```

Assertions:

```java
assertEquals(1, found.size());
assertEquals(
    new StockId("shop-a", "BOOK-JPA"),
    found.get(0).getId()
);
```

### 8.1. Never Query Using SQL Column Names in JPQL

`s.id.tenantId` is the entity attribute path; `tenant_id` is the database column name. JPQL uses entity model attribute names.

### 8.2. Querying by Partial Key

A query `where s.id.tenantId = :tenant` can return multiple stocks. Do not call `getSingleResult` unless the uniqueness predicate is genuinely sufficient.

### 8.3. Tenant Security

A request specifying SKU without a `tenantId` filter could pull another tenant's stock. Add integration tests with two tenants sharing the same SKU.

### 8.4. Query Caches Can Mask SQL Behavior

If measuring query counts, control L1/L2/query caches. For correctness tests, ensuring accurate data/tenant scoping is primary.

---

## 9. Testing Uniqueness of the Entire Composite Key

Setup:

```text
Existing:
  (tenant_id='shop-a', sku='BOOK-JPA')

Attempt:
  (tenant_id='shop-a', sku='BOOK-JPA') -> conflict

Allowed:
  (tenant_id='shop-b', sku='BOOK-JPA')
  (tenant_id='shop-a', sku='BOOK-SPRING')
```

### 9.1. Test Java Identity Collision Separately from DB PK Collision

Calling `persist` on two distinct entities with the same key inside **one EntityManager** allows the provider to catch the conflict before SQL.

To test the DB constraint:

1. Persist the first row in transaction A and commit.
2. Open a fresh EntityManager B without any managed instance for that key.
3. Attempt to persist the second row.
4. Observe the exception at `persist`/`flush`/`commit`.
5. Roll back transaction B.
6. Open a fresh context and confirm only one committed row exists.

### 9.2. Do Not Assert Every Provider Throws EntityExistsException

Depending on timing and exception translation, it could be `EntityExistsException`, a provider-specific persistence exception, a JDBC/constraint wrapper, or Spring `DataIntegrityViolationException`. Assert **conflict semantics**, DB state, and the exception class matching your target stack.

### 9.3. Do Not Continue Using a Failed Transaction

After a flush/commit failure, the transaction may be rollback-only/aborted. Do not catch it and keep calling repositories in that transaction to "see what's left."

### 9.4. Unique Constraints Must Physically Exist

If production schemas are managed by Flyway/Liquibase, tests must run real migrations instead of trusting annotations to create PKs.

---

## 10. @IdClass: The Second Way to Map Composite Keys

An entity declares ID attributes directly:

```java
import jakarta.persistence.*;
import java.io.Serializable;
import java.util.Objects;

public class StockIdClass implements Serializable {

    private String tenantId;
    private String sku;

    public StockIdClass() {}

    public StockIdClass(String tenantId, String sku) {
        this.tenantId = tenantId;
        this.sku = sku;
    }

    public String getTenantId() { return tenantId; }
    public String getSku() { return sku; }

    @Override
    public boolean equals(Object object) {
        if (this == object) return true;
        if (!(object instanceof StockIdClass other)) return false;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(sku, other.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, sku);
    }
}

@Entity
@IdClass(StockIdClass.class)
@Table(name = "warehouse_stock_idclass")
public class StockWithIdClass {

    @Id
    @Column(name = "tenant_id")
    private String tenantId;

    @Id
    @Column(name = "sku")
    private String sku;

    @Column(name = "quantity")
    private int quantity;

    protected StockWithIdClass() {}

    public StockWithIdClass(
            String tenantId,
            String sku,
            int quantity
    ) {
        this.tenantId = tenantId;
        this.sku = sku;
        this.quantity = quantity;
    }

    public int getQuantity() { return quantity; }
}
```

### 10.1. ID Class Must Match Names and Types

`StockIdClass` declares `tenantId` and `sku` with names/types matching the ID attributes on the entity. Mismatched names or types can cause mapping bootstrap errors.

### 10.2. JPQL Syntax Differs

With `@IdClass`, queries reference `s.tenantId` and `s.sku`; with `@EmbeddedId`, `s.id.tenantId` and `s.id.sku`.

### 10.3. Calling find Differs

```java
StockWithIdClass stock = em.find(
    StockWithIdClass.class,
    new StockIdClass("shop-a", "BOOK-JPA")
);
```

### 10.4. Test Matrix for @IdClass

- Provider bootstraps cleanly.
- Persist/flush/clear/find using a fresh ID object.
- Query by both `@Id` attributes.
- No cross-tenant mixing on shared SKUs.
- Duplicate keys blocked by DB.
- ID class equality/hashCode work accurately.
- Schema defines composite primary key.

### 10.5. Do Not Assume @IdClass and @EmbeddedId Are Automatically Interchangeable Everywhere

Associations participating in IDs / derived identity have specific rules. Choose a mapping suited to the model and test its exact JPQL and schema.

---

## 11. Composite Keys and @MapsId

A `StockMovement` record belongs to a `WarehouseStock` and is numbered `sequenceNo` within that stock.

Three-part composite key:

```java
@Embeddable
public class MovementId implements Serializable {

    private String tenantId;
    private String sku;
    private Long sequenceNo;

    protected MovementId() {}

    public MovementId(
            String tenantId,
            String sku,
            Long sequenceNo
    ) {
        this.tenantId = tenantId;
        this.sku = sku;
        this.sequenceNo = sequenceNo;
    }

    public String getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    public Long getSequenceNo() { return sequenceNo; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof MovementId other)) return false;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(sku, other.sku)
            && Objects.equals(sequenceNo, other.sequenceNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, sku, sequenceNo);
    }
}
```

Mapping the association to an ID portion:

```java
@Entity
@Table(name = "stock_movement")
public class StockMovement {

    @EmbeddedId
    private MovementId id;

    @MapsId("stockKey")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumns({
        @JoinColumn(
            name = "tenant_id",
            referencedColumnName = "tenant_id"
        ),
        @JoinColumn(
            name = "sku",
            referencedColumnName = "sku"
        )
    })
    private WarehouseStock stock;

    @Column(name = "delta", nullable = false)
    private int delta;

    protected StockMovement() {}
}
```

**Important:** `@MapsId("stockKey")` above is valid only if `MovementId` actually declares a `stockKey` attribute of type `StockId`. With flat `tenantId` and `sku` fields as in the earlier `MovementId` snippet, you must **update the ID design to match**. This is a common place for mapping errors.

A consistent design:

```java
@Embeddable
public class MovementId implements Serializable {

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "tenantId",
            column = @Column(name = "tenant_id")
        ),
        @AttributeOverride(
            name = "sku",
            column = @Column(name = "sku")
        )
    })
    private StockId stockKey;

    @Column(name = "sequence_no")
    private Long sequenceNo;

    protected MovementId() {}

    public MovementId(StockId stockKey, Long sequenceNo) {
        this.stockKey = stockKey;
        this.sequenceNo = sequenceNo;
    }

    public StockId getStockKey() { return stockKey; }
    public Long getSequenceNo() { return sequenceNo; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof MovementId other)) return false;
        return Objects.equals(stockKey, other.stockKey)
            && Objects.equals(sequenceNo, other.sequenceNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(stockKey, sequenceNo);
    }
}
```

In this **consistent** version, `@MapsId("stockKey")` maps the `stockKey` portion of `MovementId` from `WarehouseStock.id`. `StockMovement` above uses this **second version of `MovementId`**—both `MovementId` classes do not coexist.

### 11.1. Expected DDL

```sql
CREATE TABLE stock_movement (
    tenant_id VARCHAR(64) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    sequence_no BIGINT NOT NULL,
    delta INTEGER NOT NULL,
    PRIMARY KEY (tenant_id, sku, sequence_no),
    CONSTRAINT fk_movement_stock
        FOREIGN KEY (tenant_id, sku)
        REFERENCES warehouse_stock(tenant_id, sku)
);
```

### 11.2. Three Mandatory Assertions

- Movement PK is the tuple `(tenant, sku, sequenceNo)`.
- Composite FK references `WarehouseStock(tenant,sku)` accurately.
- Upon persisting movement, ID components match the association.

### 11.3. Never Allocate sequenceNo via Uncontrolled MAX+1 Under Concurrency

Two concurrent transactions can pick the same `sequenceNo`. If exact allocation is required, design explicit allocators/locking or DB uniqueness with responsible retries.

### 11.4. Do Not Arbitrarily Duplicate Writable Column Mappings

If both `@EmbeddedId` and `@JoinColumns` map the same columns as writable without `@MapsId` or proper rules, Hibernate may report repeated column mappings or persistence inconsistencies.

---

## 12. Testing @MapsId and Composite Foreign Keys

Scenario:

1. Persist `WarehouseStock(id=(shop-a,BOOK-JPA))`.
2. Persist `StockMovement` with `MovementId(stockId,1)` and association to Stock.
3. Flush and clear.
4. Find Movement using the full ID.
5. Read `movement.getStock().getId()`.
6. Verify association ID equals `MovementId.stockKey`.
7. Query DB to confirm PK/FK columns.

Pseudo integration test:

```java
@Test
void movementReferencesExactlyMatchingStockKey() {
    StockId stockId = new StockId("shop-a", "BOOK-JPA");

    WarehouseStock stock = new WarehouseStock(stockId, 9);
    em.persist(stock);

    MovementId movementId = new MovementId(stockId, 1L);
    StockMovement movement =
        new StockMovement(movementId, stock, +3);

    em.persist(movement);
    em.flush();
    em.clear();

    StockMovement reloaded =
        em.find(StockMovement.class, movementId);

    assertNotNull(reloaded);
    assertEquals(
        stockId,
        reloaded.getStock().getId()
    );
    assertEquals(
        stockId,
        reloaded.getId().getStockKey()
    );
}
```

`new StockMovement(id,stock,delta)` and getters are reasonable API additions for the entity fixture to implement in your project. These snippets illustrate assertion strategy rather than a standalone compilable source file.

### 12.1. Test FK Violations Separately

Attempt to persist a Movement referencing a nonexistent Stock through a valid mapping path, then flush/commit: the database must reject it if the FK truly exists.

### 12.2. Test Mismatched Tenant/SKU

A Stock in tenant A must never automatically attach to a Movement ID containing tenant B. Constructors/services should uphold this invariant; if mappings do not block it automatically, add validation tests.

### 12.3. Test Cascade Lifecycle

If `Movement` places `CascadeType.PERSIST` toward an already-existing `Stock`, cascade could try to re-persist a shared parent unexpectedly. Usually attach a managed reference to an independent Stock rather than cascading creation.

---

## 13. Testing Key Immutability and Identity Map Stability

A vital negative test confirms **the domain forbids mutating keys**.

```java
StockId key = new StockId("shop-a", "BOOK-JPA");
WarehouseStock stock = new WarehouseStock(key, 5);

em.persist(stock);
em.flush();
```

Never do this:

```java
// Suppose an unsafe setter existed:
stock.getId().setSku("BOOK-SPRING");
```

### 13.1. Why Is It Wrong?

The persistence context indexed the entity under its original persistent identity. Changing the ID inside a managed object invalidates mappings/state and can throw exceptions or cause non-portable behavior.

### 13.2. Testing Immutability Through API Design

- Private ID fields.
- No public mutation methods.
- Constructors reject null/blank key parts.
- If "changing SKU" is required, design a domain operation creating a new identity and migrating data under transaction/foreign-key rules.

### 13.3. Equality Plus Mutable Keys Is a Double Bug

If a key sits inside a `HashSet` and its `hashCode` changes, Java collections can no longer look it up accurately either. Composite keys must be stable value objects.

---

## 14. Testing Alignment Between @EmbeddedId and Database Column Types

Mappings like:

```java
@Column(name = "tenant_id", length = 64)
private String tenantId;

@Column(name = "sku", length = 80)
private String sku;
```

do not guarantee the production schema matches. Tests running against real migrations must verify:

- `tenant_id`/`sku` have accurate types and lengths.
- PK includes both columns, in an order meaningful for index performance.
- Composite FKs point to matching column types and lengths.
- SKU collation fits domain rules.
- `NOT NULL` is enforced.
- No unintended unique constraint exists solely on `sku`.

### 14.1. Target DB Engine Matters

H2 and PostgreSQL can differ on case sensitivity, collation, constraint violation timing, and generated SQL. Correctness integration tests should run on the target engine when these factors matter.

### 14.2. Test Unicode, Case, and Whitespace

Are SKUs case-sensitive? Should `"BOOK-JPA"` and `"book-jpa"` count as one key? Decide in the domain and test both Java normalization and DB uniqueness.

### 14.3. Test Different Tenants with the Same SKU

This case catches missing columns in PKs or JPQL predicates.

---

## 15. Composite Keys in Spring Data JPA

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface WarehouseStockRepository
        extends JpaRepository<WarehouseStock, StockId> {
}
```

### 15.1. Repository ID Type Is StockId

`findById(new StockId("shop-a","BOOK-JPA"))`, not `findById("BOOK-JPA")`.

### 15.2. Distinguish save from Create-Only

`repository.save` chooses between `persist` and `merge` based on `isNew` detection. With a non-null assigned composite ID, a new entity may be classified as existing unless `@Version`, `Persistable`, or custom new-detection is used.

### 15.3. Inspect Actual SQL Emitted

Do not assert only that the repository returns an entity; observe INSERT/UPDATE/SELECT behavior when create semantics matter. `merge` is not a safe create-only operation for every assigned ID.

### 15.4. DataJpaTest Rollback

`@DataJpaTest` normally runs each test in a transaction that rolls back at test completion. That is great for fixture isolation, yet **does not verify durability across commit**. Testing commits or unique concurrency requires separate controlled transactions.

---

# Part II — Entity Inheritance

## 16. Java Inheritance vs. JPA Inheritance

In Java:

```java
abstract class Payment {
    // ...
}
class CardPayment extends Payment {
    // ...
}
class BankTransferPayment extends Payment {
    // ...
}
```

JPA additionally needs to know:

- Which type is the entity root?
- What strategy maps root/subtypes to tables?
- How are primary keys shared?
- Is there a discriminator column?
- How does JPQL `from Payment p` return subtypes?
- Which subtype does the provider instantiate when reading a row?
- Does each subtype carry distinct constraints/columns?

### 16.1. Three Main Strategies

| `@Inheritance` strategy | Table layout | What to test |
|---|---|---|
| `SINGLE_TABLE` | One table for root and all subclasses | Discriminator, nullable subtype columns, polymorphic reads |
| `JOINED` | Root table and subtype tables joined on PK | PK/FK across tables, joins, row reconstruction |
| `TABLE_PER_CLASS` | One table per concrete class | Polymorphic queries/UNION, globally unique IDs, schema |

### 16.2. Default Strategy

In an entity inheritance hierarchy without `@Inheritance`, JPA defaults to `SINGLE_TABLE`. For non-trivial projects, declare the strategy explicitly for readable migrations and tests.

### 16.3. Mapped Superclass Is Not an Inheritance Root Entity

`@MappedSuperclass` shares mappings across subclasses, yet the superclass itself is not an entity you can query directly via `from MappedBase` like a polymorphic root entity.

---

## 17. SINGLE_TABLE Model for Payment

Base entity:

```java
package com.example.payment;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "payment")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 24
)
public abstract class Payment {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "payment_id_generator"
    )
    @SequenceGenerator(
        name = "payment_id_generator",
        sequenceName = "payment_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "amount", nullable = false, precision = 18, scale = 2)
    private BigDecimal amount;

    @Version
    @Column(name = "row_version")
    private Long version;

    protected Payment() {}

    protected Payment(String tenantId, BigDecimal amount) {
        this.tenantId = tenantId;
        this.amount = amount;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public BigDecimal getAmount() { return amount; }
}
```

Subtypes:

```java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {

    @Column(name = "payment_token_ref")
    private String tokenReference;

    protected CardPayment() {}

    public CardPayment(
            String tenantId,
            BigDecimal amount,
            String tokenReference
    ) {
        super(tenantId, amount);
        this.tokenReference = tokenReference;
    }

    public String getTokenReference() {
        return tokenReference;
    }
}

@Entity
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {

    @Column(name = "bank_reference")
    private String bankReference;

    protected BankTransferPayment() {}

    public BankTransferPayment(
            String tenantId,
            BigDecimal amount,
            String bankReference
    ) {
        super(tenantId, amount);
        this.bankReference = bankReference;
    }

    public String getBankReference() {
        return bankReference;
    }
}
```

Never store raw card numbers in examples. `tokenReference` is a surrogate reference with its own security boundary, not automatically public.

### 17.1. Model DDL

```sql
CREATE TABLE payment (
    id BIGINT PRIMARY KEY,
    payment_kind VARCHAR(24) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    row_version BIGINT,
    payment_token_ref VARCHAR(120),
    bank_reference VARCHAR(120)
);
```

### 17.2. Why Can Subtype Columns Be Nullable?

In `SINGLE_TABLE`, `CardPayment` has no `bank_reference` and `BankTransferPayment` has no `payment_token_ref`. A table-wide `NOT NULL` on a subtype-specific column blocks inserting other subtypes. Use discriminator-conditional DB `CHECK` constraints if business rules require it.

### 17.3. Tests Must Not Check Only Subtype Objects

Prove the discriminator value and subtype columns write/read properly and do not leak fields of other subtypes into DTOs.

---

## 18. Testing SINGLE_TABLE Round-Trip and Subtype Discrimination

```java
@Test
void cardPaymentRoundTripHasCorrectConcreteType() {
    CardPayment card = new CardPayment(
        "shop-a",
        new BigDecimal("120.50"),
        "token-ref-test"
    );

    em.persist(card);
    em.flush();

    Long id = card.getId();
    em.clear();

    Payment reloaded = em.find(Payment.class, id);

    assertInstanceOf(CardPayment.class, reloaded);
    CardPayment typed = (CardPayment) reloaded;

    assertEquals(
        new BigDecimal("120.50"),
        typed.getAmount()
    );
    assertEquals(
        "token-ref-test",
        typed.getTokenReference()
    );
}
```

### 18.1. assertInstanceOf Requires Supporting JUnit Version

This example uses JUnit Jupiter API; on legacy JUnit, use `assertTrue(reloaded instanceof CardPayment)`.

### 18.2. Test BankTransferPayment Correspondingly

A separate test persists `BankTransferPayment` and verifies `em.find(Payment.class, id)` returns the right concrete subtype.

### 18.3. Reading Through the Root Entity Is Crucial

Calling only `em.find(CardPayment.class, id)` does not fully test polymorphic dispatch from the root class.

### 18.4. Optional Raw Discriminator Queries

To verify schema mappings, read `payment_kind` via native SQL; do not mutate raw discriminators unless explicitly testing data corruption handling.

---

## 19. Testing JPQL Polymorphic Queries

Querying the root:

```java
List<Payment> payments = em.createQuery(
    """
    select p
    from Payment p
    where p.tenantId = :tenant
    order by p.id
    """,
    Payment.class
)
.setParameter("tenant", "shop-a")
.getResultList();
```

If one `CardPayment` and one `BankTransferPayment` were persisted in tenant A, assert:

- Exactly 2 payment entities returned.
- Both hold the right subclasses.
- Amounts are exact.
- Tenant B's payments do not appear.

### 19.1. Root Queries Return Subclasses

With valid entity inheritance mappings, `from Payment` executes polymorphically across the entity hierarchy. This distinguishes it from `@MappedSuperclass`.

### 19.2. Do Not Rely on Order Without ORDER BY

JPA result ordering is not guaranteed to match insertion order. Add explicit `order by` or compare sets of IDs if assertions check ordering.

### 19.3. Subtype-Only Queries

```jpql
select c
from CardPayment c
where c.tenantId = :tenant
```

Expected: only `CardPayment` instances; never `BankTransferPayment`.

---

## 20. Testing TYPE in JPQL

`TYPE` expresses subtype predicates:

```java
List<Payment> cards = em.createQuery(
    """
    select p
    from Payment p
    where type(p) = CardPayment
      and p.tenantId = :tenant
    """,
    Payment.class
)
.setParameter("tenant", "shop-a")
.getResultList();
```

Some syntaxes reference entity types by entity name. Certain provider/versions support binding type parameters; consult your stack documentation for dynamic type filtering.

### 20.1. Test TYPE per Strategy

With `SINGLE_TABLE`, the provider normally filters on the discriminator. With `JOINED`/`TABLE_PER_CLASS`, SQL strategies differ. **Test result semantics** first, then measure SQL if performance matters.

### 20.2. Do Not Use Java Class Names as SQL Literals

`TYPE(p)` belongs to JPQL's entity type system, not table-level `WHERE payment_kind = 'CardPayment'`.

### 20.3. Testing Unknown Discriminators

A row carrying an unrecognized discriminator can cause provider errors or distinct behavior. When testing legacy/corrupt data handling, build controlled database fixtures and verify expected provider handling—do not assume unknown values turn into a root `Payment`.

---

## 21. TREAT in JPQL

`TREAT` enables referencing subtype-specific attributes in queries.

Example:

```java
List<Payment> results = em.createQuery(
    """
    select p
    from Payment p
    where treat(p as CardPayment).tokenReference = :tokenRef
      and p.tenantId = :tenant
    """,
    Payment.class
)
.setParameter("tokenRef", "token-ref-test")
.setParameter("tenant", "shop-a")
.getResultList();
```

### 21.1. Querying Subtype-Specific Fields

`Payment` lacks `tokenReference`. `TREAT` expresses an entity path downcast in JPQL.

### 21.2. Verify Other Subtypes Are Excluded

Even if a `BankTransferPayment` holds a `bankReference` matching `tokenRef`, the query must match only the `CardPayment` subtype without comparing the wrong column.

### 21.3. Portability Concerns

`TREAT` syntax, Criteria equivalents, and SQL rendering vary across JPA versions, providers, and dialects. If portable JPQL is required, run integration tests on all target providers/databases rather than only parsing query strings.

### 21.4. Do Not Use TYPE/TREAT to Skip Authorization

Tenant and ownership predicates are still required in the same query.

---

## 22. Testing JOINED Inheritance

Suppose we switch the hierarchy to:

```java
@Entity
@Table(name = "payment_root")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class JoinedPayment {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "joined_payment_seq"
    )
    @SequenceGenerator(
        name = "joined_payment_seq",
        sequenceName = "joined_payment_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "amount", nullable = false)
    private BigDecimal amount;

    protected JoinedPayment() {}
}

@Entity
@Table(name = "card_payment")
public class JoinedCardPayment extends JoinedPayment {

    @Column(name = "payment_token_ref")
    private String tokenReference;

    protected JoinedCardPayment() {}
}
```

This is a **distinct hierarchy**, not mutating the strategy annotation of the same hierarchy at runtime.

### 22.1. Expected Schema

```text
payment_root
  id (PK)
  amount

card_payment
  id (PK and FK to payment_root.id)
  payment_token_ref
```

### 22.2. Round-Trip Test

Persist `JoinedCardPayment`, flush/clear, and find via the `JoinedPayment` root. The result must be `JoinedCardPayment` with both base and subtype fields populated.

### 22.3. Inspect Database Rows

A `JOINED` `CardPayment` typically corresponds to one row in the root table and one row in the subtype table sharing the same key. DB migrations must define matching PK/FK constraints.

### 22.4. Test Transaction Atomicity

If the subtype INSERT fails due to a constraint, the root row must not commit in the same transaction either. Test post-failure rollback state via a fresh transaction.

### 22.5. Join Query Performance

Polymorphic `JOINED` queries can require multiple joins. Test SQL plans and row counts on the target database if endpoints frequently query a large hierarchy root.

---

## 23. Testing TABLE_PER_CLASS Inheritance

```java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class PaymentTablePerClass {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "amount")
    private BigDecimal amount;

    protected PaymentTablePerClass() {}
}

@Entity
@Table(name = "card_payment_concrete")
public class CardPaymentConcrete
        extends PaymentTablePerClass {

    @Column(name = "payment_token_ref")
    private String tokenReference;

    protected CardPaymentConcrete() {}
}
```

### 23.1. One Table per Concrete Entity

Inherited base columns repeat across each concrete table per mapping strategy. There is no shared root table as in `JOINED`.

### 23.2. Polymorphic Root Queries

The provider may emit SQL `UNION`/`UNION ALL` to return multiple subtypes. Test `from PaymentTablePerClass` and verify returned concrete types.

### 23.3. Hierarchy-Wide ID Uniqueness

If queries or associations use root identity, generated IDs must not collide across subtype tables. A shared sequence is often suitable; independent per-table `IDENTITY` counters can collide or be unsupported by providers under this strategy.

### 23.4. Performance Testing When Needed

With many subclasses, polymorphic queries may be costlier than other table scans/joins. Never assume `TABLE_PER_CLASS` is always slow or fast; measure workloads with realistic data distributions.

### 23.5. Mind Database Dialects

Some providers/dialects restrict `TABLE_PER_CLASS` unions, generators, or relationships. Integration tests on a production-like DB are essential.

---

## 24. Test Matrix for Three Inheritance Strategies

| Case | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
|---|---|---|---|
| Persist subtype & reload via root | Required | Required | Required |
| Query base root returns all subtypes | Required | Required | Required |
| Query subtype returns only that type | Yes | Yes | Yes |
| `TYPE`/`TREAT` | Yes | Yes | Yes, per provider support |
| Discriminator column | Core focus | Strategy/provider dependent | Not the same pattern |
| PK/FK between root & subtype tables | None | Core focus | No root FK |
| Subclass-only columns | Nullable in shared table | In subtype table | In concrete table |
| Hierarchy-wide ID uniqueness | Single PK table | Root PK | Watch generator |
| Polymorphic query plan | Single-table filter | Joins | Unions |
| Rollback on subtype insert failure | Transaction test | Especially critical | Transaction test |

### 24.1. Do Not Switch Strategies Just Because One Test Is Slow

Inheritance strategy impacts migrations, schemas, query plans, constraints, association targets, and lifecycles. Evaluate architecture alongside real data.

### 24.2. Shared Test Contracts Across Mappings

You can build abstract test utilities for "persist subtype A/B → clear → root query → right count/types," while keeping distinct entity setups and mappings per strategy.

---

## 25. @MappedSuperclass Is Not a Polymorphic Entity

Example:

```java
@MappedSuperclass
public abstract class AuditedRecord {

    @Column(name = "created_at", nullable = false)
    protected Instant createdAt;

    @Column(name = "created_by")
    protected String createdBy;
}

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder extends AuditedRecord {

    @Id
    private Long id;

    protected PurchaseOrder() {}
}
```

### 25.1. Required Assertions

- `createdAt`/`createdBy` columns exist on `purchase_order`.
- Persisting/reading `PurchaseOrder` populates inherited attributes properly.
- `from PurchaseOrder` queries work.
- Do not expect `from AuditedRecord` to work as an entity root query.

### 25.2. Mapped Superclass Has No Separate Table

Do not create an `audited_record` DDL table solely because a class carries `@MappedSuperclass`.

### 25.3. Unit Tests Can Verify Inherited Domain Methods

Yet persistence mappings still need integration tests, especially if subclasses override columns or access types.

### 25.4. Do Not Confuse with Plain Java Base Classes

An unannotated Java superclass may declare fields, yet JPA mapping rules for inherited fields differ; never assume it behaves like `@MappedSuperclass`.

---

## 26. Inheritance and AccessType

In JPA, placing `@Id` on a field normally establishes **field access** across the hierarchy unless overridden; placing it on a getter establishes **property access**.

### 26.1. Common Mistake

Base entity uses field access, while a subclass puts an annotation on a getter expecting it to take effect. Mappings can be ignored or become inconsistent without explicit `@Access`.

### 26.2. Test Bootstrap + Database Columns

Never check only getters after persist, since a getter returns the Java field even if the column was never mapped. Flush/clear/reload and inspect schema/SQL.

### 26.3. Overriding Inherited Fields

`@AttributeOverride` can be used in appropriate setups to change column mappings of inherited basic attributes. Test class-specific columns and schema accuracy.

### 26.4. Limitations of Reflection-Based Tests

Reading annotations via reflection does not prove how the provider resolves metadata across inheritance, mapped superclasses, or XML overrides. Runtime persistence tests are far more reliable.

---

## 27. Inheritance and Optimistic Locking

Root entity `Payment` declares `@Version`. When a subtype is updated:

1. Load `CardPayment` at version V.
2. Another transaction updates the same row/identity and commits.
3. First transaction tries updating stale state.
4. Expect optimistic conflict per JPA/provider semantics.

### 27.1. Where Does Version Live?

In `SINGLE_TABLE`, the shared row holds version. In `JOINED`, version typically resides on the root table when declared on the base. Migration/SQL tests must confirm version columns and update paths.

### 27.2. Subtypes Are Not Independent Transactions

`CardPayment` and base `Payment` share one persistent entity identity. Updating subtype fields still obeys the entity hierarchy's version/concurrency policy.

### 27.3. Testing Post-Failure Update State

After `OptimisticLockException`, roll back the transaction and reload via a fresh EntityManager; never treat the stale instance as expected DB state.

---

# Part III — Value Objects and @Embeddable

## 28. How Entities Differ from Value Objects

An **entity** has independent identity, can be loaded via `EntityManager.find`, and is managed by lifecycle rules.

A **value object** is distinguished by its attribute values. It has no independent persistent identity and in JPA can be modeled using `@Embeddable`, `@Embedded`, or `@ElementCollection`.

Example `PostalAddress`:

```text
street   = "12 Main Road"
city     = "Da Nang"
postCode = "550000"
```

Two `PostalAddress` objects with identical attribute values are equal by domain equality even when `a != b`.

### 28.1. Value Objects Are Typically API-Immutable

To change an address, create a `new PostalAddress(...)` and assign it to the owner instead of mutating internal fields on a value object shared across references.

### 28.2. @Embeddable Still Has JPA Requirements

Providers must instantiate/hydrate instances via constructors and access mappings per spec and version. Do not assume every Java `record` or `final` class is a portable embeddable across all JPA providers.

### 28.3. Not Every Value Object Uses @Embeddable

A single-column value type can use `AttributeConverter` (e.g., `EmailAddress` → `VARCHAR`). A collection of values can use `@ElementCollection`.

---

## 29. @Embeddable PostalAddress Model

```java
package com.example.customer;

import jakarta.persistence.*;
import java.util.Objects;

@Embeddable
public class PostalAddress {

    @Column(name = "street", length = 200)
    private String street;

    @Column(name = "city", length = 100)
    private String city;

    @Column(name = "postal_code", length = 30)
    private String postalCode;

    protected PostalAddress() {}

    public PostalAddress(
            String street,
            String city,
            String postalCode
    ) {
        this.street = requireText(street);
        this.city = requireText(city);
        this.postalCode = requireText(postalCode);
    }

    private static String requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Address component required"
            );
        }
        return value;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof PostalAddress other)) return false;

        return Objects.equals(street, other.street)
            && Objects.equals(city, other.city)
            && Objects.equals(postalCode, other.postalCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode);
    }
}
```

### 29.1. Value Equality

```java
assertEquals(
    new PostalAddress("12 Main Road", "Da Nang", "550000"),
    new PostalAddress("12 Main Road", "Da Nang", "550000")
);
```

### 29.2. Validation in Constructors

Unit tests verify null/blank checks. However, JPA requires a no-arg constructor and can hydrate fields directly, so **constructor validation does not replace database or Bean Validation constraints** on every path.

### 29.3. API-Level Immutability

There are no setters. Under JPA field access, the provider still sets fields during reads. Never conclude an entity is deeply immutable if it holds mutable collections internally.

---

## 30. Two @Embedded Fields of the Same Type Need @AttributeOverrides

An entity with billing and shipping addresses:

```java
@Entity
@Table(name = "customer_profile")
public class CustomerProfile {

    @Id
    @Column(name = "customer_id")
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "billing_street")
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "billing_city")
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "billing_postal_code")
        )
    })
    private PostalAddress billingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "shipping_street")
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "shipping_city")
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "shipping_postal_code")
        )
    })
    private PostalAddress shippingAddress;

    @Version
    private Long version;

    protected CustomerProfile() {}

    public CustomerProfile(
            Long id,
            String tenantId,
            PostalAddress billing,
            PostalAddress shipping
    ) {
        this.id = id;
        this.tenantId = tenantId;
        this.billingAddress = billing;
        this.shippingAddress = shipping;
    }

    public Long getId() { return id; }
    public PostalAddress getBillingAddress() {
        return billingAddress;
    }
    public PostalAddress getShippingAddress() {
        return shippingAddress;
    }

    public void changeShippingAddress(PostalAddress next) {
        this.shippingAddress = next;
    }
}
```

### 30.1. Expected Columns

```text
customer_profile
  customer_id
  tenant_id
  billing_street
  billing_city
  billing_postal_code
  shipping_street
  shipping_city
  shipping_postal_code
  version
```

### 30.2. Failure Mode When Overrides Are Missing

The provider may report repeated column mappings, or metadata / implicit naming strategies may produce unexpected column names. Do not rely on naming strategies to disambiguate pairs of same-type embeddables automatically.

### 30.3. Test Reading Each Group Distinctly

If billing and shipping hold identical values, swapped column mappings can sneak past tests. **Use clearly distinct fixtures for each address**.

---

## 31. Testing Embedded Round-Trip

```java
@Test
void twoEmbeddedAddressesUseDifferentColumns() {
    PostalAddress billing = new PostalAddress(
        "1 Billing Street", "Hanoi", "100000"
    );

    PostalAddress shipping = new PostalAddress(
        "9 Delivery Road", "Da Nang", "550000"
    );

    CustomerProfile profile = new CustomerProfile(
        101L, "shop-a", billing, shipping
    );

    em.persist(profile);
    em.flush();
    em.clear();

    CustomerProfile reloaded =
        em.find(CustomerProfile.class, 101L);

    assertEquals(
        billing,
        reloaded.getBillingAddress()
    );
    assertEquals(
        shipping,
        reloaded.getShippingAddress()
    );
    assertNotEquals(
        reloaded.getBillingAddress(),
        reloaded.getShippingAddress()
    );
}
```

### 31.1. Why Clear?

Without `clear`, `em.find` can return the exact same object from the persistence context without proving billing and shipping mapped to separate columns.

### 31.2. Verifying Exact Column Names

Use metadata inspection or native SQL reads on `billing_street` and `shipping_street`, alongside the JPA integration test verifying round-trip.

### 31.3. Testing Empty/Null Addresses

If shipping is optional, test `shippingAddress == null`; check composite null-column behavior on your target provider/database, particularly when some columns are null and others non-null.

---

## 32. Embedded Null Semantics and Partial Null Columns

JPA embeddables normally lack independent identity. A group of embedded columns all set to `NULL` may materialize as `null` or as an object with null fields depending on mapping, provider settings, and version.

### 32.1. Never Assume a Single Universal Representation

If the domain treats "no address" as `null`, integration-test that behavior on the target provider. For partially null fields, define domain interpretation explicitly as well.

### 32.2. @AttributeOverride Nullable Settings

If an embedded object is optional, do not set `nullable=false` on every embedded column unless owner state handles null prevention. Schema constraints must match the domain.

### 32.3. Use an Explicit Presence Field If Needed

When business rules distinguish "no address" from "address object with missing fields," add a status column or explicit convention instead of relying on provider null inference.

### 32.4. Testing Null Reads and Writes

- Persist profile with `shipping = null`.
- Flush/clear/reload.
- Transition `shipping` from null to non-null.
- Flush/clear/read.
- Transition back to null and verify columns.
- Verify business validation and schemas allow these transitions properly.

---

## 33. Testing Value Object Replacement and Dirty Checking

Replacing shipping address:

```java
CustomerProfile profile =
    em.find(CustomerProfile.class, 101L);

PostalAddress replacement = new PostalAddress(
    "77 New Street", "Hue", "530000"
);

profile.changeShippingAddress(replacement);
em.flush();
em.clear();

CustomerProfile reloaded =
    em.find(CustomerProfile.class, 101L);

assertEquals(
    replacement,
    reloaded.getShippingAddress()
);
```

### 33.1. Replacement Is Clearer Than Internal Mutation

Replacing the value object is straightforward and easy to test. If a mutable embeddable mutates fields directly, dirty checking behavior can vary by bytecode enhancement, provider, and mapping; test explicitly.

### 33.2. Do Not Demand One SQL UPDATE per Field

Providers may update multiple owner columns even when only one embedded field changes. Test **persisted correctness** first, then inspect SQL shapes separately if performance matters.

### 33.3. Versioning

If the owner has `@Version`, updating embedded state normally counts as an update to the owner. Test version/concurrency behavior when APIs rely on optimistic locking, not just value comparisons.

### 33.4. Do Not Mutate Value Objects to Preserve Identity

`PostalAddress` has no independent ID. Domain "changing address" is not equivalent to reassigning a primary key.

---

## 34. Nested @Embeddable

You can structure:

```text
ContactInfo (@Embeddable)
   +-- email: EmailAddress-like fields
   +-- primaryAddress: PostalAddress (@Embedded)
```

Mapping:

```java
@Embeddable
public class ContactInfo {

    @Column(name = "email")
    private String email;

    @Embedded
    private PostalAddress primaryAddress;

    protected ContactInfo() {}
}
```

The owner can override nested column paths via `@AttributeOverride` following attribute path rules, such as `"contact.primaryAddress.city"` depending on embedded attribute placement.

### 34.1. Test Nested Paths Carefully

- Mapping bootstraps cleanly.
- Persist/flush/clear/reload nested fields.
- Actual column names match migrations.
- No duplicate columns when an owner holds two `ContactInfo` fields.
- Null propagation behavior is defined.

### 34.2. Mapping Paths Must Match Java Attribute Names

`postalCode` is the Java field; `postal_code` is the SQL column. `@AttributeOverride(name = "...")` uses JPA attribute paths, never SQL column names.

### 34.3. Avoid Overly Deep Object Graphs Inside Value Objects

Deeply nested embeddables produce wide SQL rows that are hard to validate and evolve. Test correctness and review model boundaries.

---

## 35. @ElementCollection: Collections of Value Objects

A Profile has multiple contact methods; each element lacks an independent entity ID.

Value type:

```java
@Embeddable
public class ContactMethod {

    @Column(name = "contact_kind", nullable = false)
    private String kind;

    @Column(name = "contact_value", nullable = false)
    private String value;

    protected ContactMethod() {}

    public ContactMethod(String kind, String value) {
        if (kind == null || kind.isBlank()
                || value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "Contact method fields required"
            );
        }
        this.kind = kind;
        this.value = value;
    }

    public String getKind() { return kind; }
    public String getValue() { return value; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof ContactMethod other)) return false;
        return Objects.equals(kind, other.kind)
            && Objects.equals(value, other.value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(kind, value);
    }
}
```

Owner association:

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "customer_contact_method",
    joinColumns = @JoinColumn(
        name = "customer_id",
        referencedColumnName = "customer_id"
    )
)
private Set<ContactMethod> contactMethods = new HashSet<>();
```

### 35.1. Why @ElementCollection?

`ContactMethod` values are owned by `CustomerProfile` and lack an independent lifecycle like a `ContactMethodEntity`.

### 35.2. No Need for em.persist(contactMethod)

`ElementCollection` is persisted through its owner. `ContactMethod` is not an entity lookupable via `em.find(ContactMethod.class, ...)`.

### 35.3. Schema Has a Collection Table

```text
customer_contact_method
  customer_id -> customer_profile.customer_id
  contact_kind
  contact_value
```

You can add a unique constraint or index on `(customer_id,kind,value)` if business/set semantics demand it, yet an in-memory JPA `Set` **does not guarantee** a DB unique constraint exists.

### 35.4. Testing Equality Is Critical

If `Set` element `equals/hashCode` is broken, duplicate contact values can slip in or items may fail to delete after modifications.

---

## 36. Testing @ElementCollection Persist and Reload

```java
@Test
void persistsValueCollection() {
    CustomerProfile profile = profileFixture(101L);

    profile.addContact(
        new ContactMethod("EMAIL", "demo@example.invalid")
    );
    profile.addContact(
        new ContactMethod("PHONE", "+84000000000")
    );

    em.persist(profile);
    em.flush();
    em.clear();

    CustomerProfile loaded =
        em.find(CustomerProfile.class, 101L);

    assertEquals(2, loaded.getContactMethods().size());
    assertTrue(
        loaded.getContactMethods().contains(
            new ContactMethod("EMAIL", "demo@example.invalid")
        )
    );
}
```

`profileFixture`, `addContact`, and `getContactMethods` are helper/domain methods in the owner class. The example highlights the key assertions.

### 36.1. Do Not Assert Set Ordering

`Set` does not guarantee iteration order; use `contains` or set equality rather than `get(0)`.

### 36.2. When Ordering Is Needed

Use `List` with matching semantics and `@OrderColumn` or `@OrderBy` per use case. Test index/order storage as well as mid-list insertion and deletion.

### 36.3. Avoid Real PII Canaries

Example contact values are synthetic data. Production tests never need real people's emails or phone numbers to verify mappings.

---

## 37. Testing @ElementCollection Add, Remove, and Replace

Cases to cover:

```text
Initial:
  [EMAIL:a, PHONE:b]

Add:
  + EMAIL:c

Remove:
  - PHONE:b

Replace:
  EMAIL:a -> EMAIL:new

Delete owner:
  collection rows deleted according to mapping/DB FK strategy
```

### 37.1. Test After Clear or in a Fresh Transaction

`Set.remove` in memory returning `true` does not prove SQL deleted the right row. Flush, clear, and read back.

### 37.2. Test Duplicate Values

Even if `Set` equality prevents adding duplicates in memory, verify DB constraints for the tuple if external JDBC writers can insert into the table.

### 37.3. More DELETE/INSERTs Than Expected Can Fire

For embeddable collections, providers may delete and re-insert multiple rows on updates; correctness tests and performance tests are separate concerns.

### 37.4. Deleting the Owner

Collection tables generally depend on the owner's lifecycle, yet verify DB rows disappear after delete + commit. FK/cascade semantics, value-collection cleanup, and actual DDL must align.

---

## 38. @ElementCollection with a Composite Owner Key

If owner `WarehouseStock` has `StockId(tenantId,sku)` and a collection of value objects:

```java
@ElementCollection
@CollectionTable(
    name = "stock_label",
    joinColumns = {
        @JoinColumn(
            name = "tenant_id",
            referencedColumnName = "tenant_id"
        ),
        @JoinColumn(
            name = "sku",
            referencedColumnName = "sku"
        )
    }
)
@Column(name = "label_text")
private Set<String> labels = new HashSet<>();
```

### 38.1. Composite Join Columns Must Be Complete

Joining solely on `sku` can mix labels across tenants sharing the same SKU or break FK mappings.

### 38.2. Test Two-Tenant Same-SKU

Seed Stock IDs `(shop-a,BOOK-JPA)` and `(shop-b,BOOK-JPA)` with distinct labels. Reload and assert zero cross-tenant leakage.

### 38.3. Index/FK Constraints

The collection table needs exact composite FK columns and likely an index on `(tenant_id,sku)`. Test migrations and database catalogs when schema accuracy matters.

### 38.4. Do Not Confuse @CollectionTable with @JoinTable Entity Associations

`@ElementCollection` stores basic/embeddable values, distinct from `@ManyToMany` entity associations.

---

## 39. AttributeConverter for Single-Column Value Types

An email value object can use a converter:

```java
public final class EmailAddress {

    private final String normalized;

    public EmailAddress(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Email required");
        }
        this.normalized = raw.trim().toLowerCase(
            Locale.ROOT
        );
    }

    public String value() { return normalized; }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof EmailAddress other
            && normalized.equals(other.normalized);
    }

    @Override
    public int hashCode() {
        return normalized.hashCode();
    }
}
```

JPA converter:

```java
@Converter(autoApply = false)
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {

    @Override
    public String convertToDatabaseColumn(
            EmailAddress attribute
    ) {
        return attribute == null
            ? null
            : attribute.value();
    }

    @Override
    public EmailAddress convertToEntityAttribute(
            String dbData
    ) {
        return dbData == null
            ? null
            : new EmailAddress(dbData);
    }
}
```

Usage:

```java
@Convert(converter = EmailAddressConverter.class)
@Column(name = "email", nullable = false)
private EmailAddress email;
```

### 39.1. Test Both Conversion Directions

- Java value → normalized DB string.
- DB string → `EmailAddress` equality.
- Null conversion policy.
- Case/whitespace normalization.
- Invalid stored values if legacy data exists.
- Queries passing converter-bound parameters per JPA/provider.

### 39.2. Converters Do Not Guarantee Uniqueness

If normalized emails must be unique in business rules, add a matching database constraint. Test races and collation against the target database.

### 39.3. Do Not Overuse Converters on @Id

JPA imposes limitations and provider-specific rules on ID, version, and relationship attributes. If a converted identifier mapping is needed, verify spec/version rules rather than assuming `AttributeConverter` works identically to basic fields on every key type.

### 39.4. Converters Are Not Encryption

Converters can implement encryption if architected properly, yet a normalizing email converter neither encrypts nor protects logs.

---

## 40. Testing Converters Against a Real Database

A test can run:

```java
@Test
void emailValueRoundTripsThroughConverter() {
    CustomerEmailEntity entity = new CustomerEmailEntity(
        200L,
        new EmailAddress("  DEMO@EXAMPLE.INVALID ")
    );

    em.persist(entity);
    em.flush();
    em.clear();

    CustomerEmailEntity loaded = em.find(
        CustomerEmailEntity.class,
        200L
    );

    assertEquals(
        new EmailAddress("demo@example.invalid"),
        loaded.getEmail()
    );
}
```

`CustomerEmailEntity` is a fixture entity holding the `EmailAddress` field from the prior section.

### 40.1. Read Raw DB Columns to Verify the Converter

```java
String dbEmail = (String) em.createNativeQuery(
    "select email from customer_email where id = ?1"
)
.setParameter(1, 200L)
.getSingleResult();

assertEquals("demo@example.invalid", dbEmail);
```

Table/column names must match the fixture mapping. Raw SQL assertions catch tests that only return cached objects without verifying conversion.

### 40.2. Test Null and Invalid DB Data

If `email` is nullable on another entity, the converter needs explicit null semantics. For invalid legacy data, policies should reject, normalize, or migrate upfront rather than having converters silently rewrite and save data.

---

## 41. Value-Object Equality and Monetary Amounts

`Money(amount,currency)` is a classic example:

```java
@Embeddable
public class Money {

    @Column(name = "amount", precision = 18, scale = 2)
    private BigDecimal amount;

    @Column(name = "currency", length = 3)
    private String currency;

    protected Money() {}

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() { return amount; }
    public String getCurrency() { return currency; }

    // equals/hashCode follow business numeric semantics
    // defined by domain, not necessarily BigDecimal.equals.
}
```

### 41.1. BigDecimal equals vs. Scale

`new BigDecimal("10.0").equals(new BigDecimal("10.00"))` is `false`, whereas `compareTo(...) == 0`. If the domain considers both numerically equal, implement consistent equality/normalization and test `hashCode` accordingly.

### 41.2. Currency Codes Need Normalization

Should `USD` and `usd` count as equal? Normalize/validate early instead of letting DB collation decide implicitly.

### 41.3. Currency Precision

Tests reading via a `DECIMAL(18,2)` column may observe DB/provider rounding or scaling. Test `10.00`, `10.01`, precision boundaries, and policies for extra decimal digits.

### 41.4. Null Invariants

Money missing currency is usually invalid; test constructors, Bean Validation, and schema `NOT NULL` whenever business rules mandate it.

---

## 42. Immutable Value-Object Pattern and Dirty Checking

Instead of:

```java
profile.getShippingAddress().setCity("Hue");
```

prefer:

```java
PostalAddress next = new PostalAddress(
    profile.getShippingAddress().getStreet(),
    "Hue",
    profile.getShippingAddress().getPostalCode()
);
profile.changeShippingAddress(next);
```

### 42.1. Testing Replacement

Flush, clear, reload, and assert `city="Hue"`.

### 42.2. When Still Using Mutable Embeddables

Write explicit tests confirming the provider detects mutations; bytecode enhancement and access types can alter behavior. Never assume mutation detection without testing it.

### 42.3. Do Not Assume Java Records Are Portable @Embeddables by Default

Some modern providers/JPA versions support record embeddables or specialized constructor binding, yet do not assume every runtime handles missing no-arg constructors / field hydration identically. For portability, standard embeddable classes remain safer.

### 42.4. Do Not Auto-Serialize Value Objects to JSON When Holding Internal Fields

A value object with sound equality can still hold PII; response DTOs should select fields per authorization rules.

---

# Part IV — Test Infrastructure

## 43. Testing on H2 vs. the Target Database

H2 is great for fast tests, yet can differ from production databases in:

- Composite PK column collation / case sensitivity.
- FKs, constraints, and deferred constraints.
- Sequence and identity generation.
- `JOINED`/`TABLE_PER_CLASS` polymorphic SQL.
- `DISTINCT`/`UNION` query plans.
- JSON/UUID/ENUM/DATE/TIMESTAMP mappings.
- Locking/isolation/concurrent writes.
- Composite index uniqueness behavior.

### 43.1. Logical Layering

- Unit tests: no database.
- Fast JPA mapping tests: embedded DBs may work where compatibility helps.
- Target provider/dialect integration correctness: Testcontainers / target DB.
- Concurrency/schema/performance tests: database matching deployment as closely as possible.

### 43.2. Never Conclude PostgreSQL Schemas Are Valid Based on H2

H2 compatibility mode only approximates syntax/behavior partially. It does not execute PostgreSQL's planner or collation rules.

### 43.3. Never Switch Production Databases Just to Simplify Testing

Test environments should adapt to simulate production, not compromise architectural choices.

---

## 44. Sample Testcontainers + Spring Data JPA

Example for Spring Boot / JUnit 5 with PostgreSQL:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@DataJpaTest
@Testcontainers
class StockMappingIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void dataSourceProperties(
            DynamicPropertyRegistry registry
    ) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Test
    void canLoadCompositeKey() {
        // Inject TestEntityManager or EntityManager;
        // apply migrations/seed via test setup;
        // then persist, flush, clear, find and assert.
    }
}
```

### 44.1. Image Version Is Illustrative

Replace `postgres:16` with the engine/version matching your target environment. Pin minor versions or digests if reproducibility demands it.

### 44.2. @DataJpaTest Default Rollback

Test methods are typically wrapped in a test-managed transaction rolled back afterward; this aids isolation yet does not prove commit durability.

### 44.3. Migrations Must Match Reality

If production uses Flyway/Liquibase, tests should run real migration scripts rather than letting Hibernate `create-drop` build a schema missing indexes/constraints.

### 44.4. Test Profiles Must Not Auto-Replace the DB Unintentionally

In some Spring Boot/test setups, `@DataJpaTest` replaces the datasource with an embedded DB. Ensure the dynamic/Testcontainers datasource is actually used, or configure `@AutoConfigureTestDatabase(replace = NONE)` per your Spring Boot version/setup.

### 44.5. Do Not Run Performance Loads in Every Unit Test

Mapping correctness tests must stay fast and repeatable. Concurrency/large-dataset tests belong in a dedicated suite.

---

## 45. Guidelines for Building Proper Test Fixtures

A risky fixture uses identical values across every test:

```java
new StockId("tenant", "sku")
```

If tests share a database, duplicate PKs cause order dependency and intermittent failures.

### 45.1. Use Deterministic Unique Keys per Test

```text
stock-embedded-basic -> shop-test-1 / SKU-A
stock-embedded-duplicate -> shop-test-2 / SKU-B
stock-mapsid -> shop-test-3 / SKU-C
```

### 45.2. Consider Cleanup

Use transaction rollbacks, schema resets, isolated containers, or FK-ordered cleanup. Never run `TRUNCATE CASCADE` on a shared database not owned by the test.

### 45.3. Never Reuse an EntityManager Across Threads

`EntityManager` has no thread-safety contract. In concurrency tests, each thread/transaction gets its own context.

### 45.4. Fixture Builders Can Mask Mappings

If a helper unexpectedly calls `merge` or `flush`, tests can misread state. Clearly indicate whether a helper persists/commits or merely builds transient objects.

---

## 46. Transaction Boundaries in Tests

Observation checkpoints:

```text
Transient object
  |
em.persist
  |
  +-- identity map contains managed instance
  |
em.flush
  |
  +-- pending SQL synchronized; not committed
  |
em.clear
  |
  +-- L1 cleared; subsequent find needs database load
  |
tx.commit
  |
  +-- commit completed or failed
  |
new EM/tx.find
  |
  +-- verify committed data
```

### 46.1. In-Transaction Mapping Tests

`persist -> flush -> clear -> find` is generally effective.

### 46.2. Testing Constraints at Commit

Some DBs support deferred constraints; tests must span the commit boundary to verify constraint outcomes.

### 46.3. Testing Rollback

When attempting to INSERT a duplicate composite PK, roll back and open a fresh EM to verify the DB holds no partial writes.

### 46.4. Test Isolation

For concurrent updates/unique keys, use separate connections/transactions, barriers, and assert state after both finish.

### 46.5. Spring Self-Invocation Caveat

If a test invokes a `@Transactional` method via `this.method()` inside the same proxy-based bean, Spring advice may not apply. Never judge transaction semantics from calls that bypass the proxy.

---

## 47. Testing SQL vs. Testing Outcomes

Two categories of assertions:

**Behavior assertions:**

```java
assertEquals(expectedId, reloaded.getId());
assertInstanceOf(CardPayment.class, reloaded);
assertEquals(expectedAddress, profile.getShippingAddress());
```

**SQL/schema assertions:**

- Table `warehouse_stock` defines a two-column PK.
- `stock_movement` defines a composite FK.
- `SINGLE_TABLE` contains a discriminator.
- `JOINED` stores root + subtype rows.
- `ElementCollection` has a collection table with accurate owner keys.
- Converter email column holds the normalized value.

### 47.1. Avoid Asserting Exact SQL Alias Strings Unless Required

Hibernate versions change aliases and formatting. Favor semantics or SQL normalization when checking performance.

### 47.2. Use Native SQL Tests Only When Verifying Physical Mappings

Querying system catalogs or raw columns is useful for schema tests; avoid overusing raw SQL and creating vendor lock-in when portability is a goal.

### 47.3. Migrations Are Ground Truth

Annotations can look right while migrations miss a constraint; behavior tests running solely on Hibernate auto-DDL will miss production mismatches.

---

## 48. Testing Concurrency with Composite Keys

Two transactions attempt to create the same key simultaneously:

```text
Transaction A:
  INSERT stock(shop-a,BOOK-JPA,10)

Transaction B:
  INSERT stock(shop-a,BOOK-JPA,20)
```

A database with a valid PK must ensure two rows with the same tuple cannot commit.

### 48.1. Do Not Rely Only on repository.exists Before INSERT

Both A and B can observe absent and both attempt INSERT. The DB PK is the final guardrail; tests can use a barrier to widen the race window.

### 48.2. Expected Outcome

One request succeeds, the other receives an appropriate conflict or failure (per timing/isolation), and committed row count for the key equals one.

### 48.3. Do Not Assume Which Thread Wins

Scheduling and lock acquisition vary across environments. Assert the invariant rather than hardcoding that A always succeeds.

### 48.4. After a Failed Insert

Roll back the failed transaction; never query state using the broken EM.

### 48.5. Test Different Tenants

A creates `(shop-a,BOOK-JPA)`, B creates `(shop-b,BOOK-JPA)`; both must succeed. This catches composite uniqueness scoped incorrectly.

---

## 49. @MapsId with Transactions and Cascading

Derived identity can depend on persisting the parent first or configuring cascade persist properly.

### 49.1. New Parent + New Child Test

- Create new Stock.
- Create Movement referencing Stock.
- Persist Stock then Movement, or cascade per domain rules.
- Flush/clear/reload.
- Verify exact PK/FK.

### 49.2. Existing Parent Test

- Persist Stock in an earlier transaction.
- Open a fresh context.
- Obtain managed Stock via `find`/`getReference` per requirements.
- Persist Movement with the matching ID.
- Avoid accidentally re-INSERTing Stock.

### 49.3. Missing Parent Test

The DB FK must block a Movement pointing to a nonexistent Stock when the schema defines the constraint. `getReference` does not verify target row existence prior to flush/access.

### 49.4. Parent Deletion Test

If a Stock has Movements, does policy allow deletion? DB FK/cascade/removal semantics must be clear. Never enable `CascadeType.REMOVE`/`orphanRemoval` arbitrarily on independent or shared entities.

---

## 50. Testing Value Objects with Optimistic Locking

`CustomerProfile` has `@Version` and embeddable `shippingAddress`.

Scenario:

```text
Tx A loads Profile#101 version=4
Tx B loads Profile#101 version=4

Tx A changes shipping address, commits -> version=5
Tx B changes billing address based on version=4,
     attempts flush/commit -> optimistic conflict
```

### 50.1. Why Do Embedded Updates Still Affect Concurrency?

Embedded columns reside in the owner entity's row. Two transactions updating two separate field groups still share the same owner version.

### 50.2. Do Not Blindly Merge Detached State After Exceptions

After `OptimisticLockException`, roll back, reload, and re-evaluate the business merge. Never overwrite newer data with stale billing/shipping values.

### 50.3. Fresh EntityManager per Transaction

If A and B share one EM, there are no two independent snapshots and the test fails to simulate real concurrency.

---

## 51. Interplay Between Composite Keys, Inheritance, and Value Objects

These three techniques can combine, increasing mapping complexity.

For example:

- `Payment` is a root entity using inheritance.
- `Payment` embeds `Money`.
- `StockMovement` uses a composite key derived from `Stock`.
- `Movement` holds `@ElementCollection` labels or metadata values.

### 51.1. Do Not Try to Cover Every Intersection in One Test

A bloated test fails for too many reasons and is painful to debug. Write small focused tests per mapping, plus a few end-to-end tests for real combinations.

### 51.2. Test Schemas for Combined Mappings

Inheritance + embeddable columns require verifying column placement per strategy; `@Embedded` inside a subclass lands in the matching table (shared in `SINGLE_TABLE`, subtype table in `JOINED`, concrete table in `TABLE_PER_CLASS`) depending on provider/mapping.

### 51.3. Test Polymorphic Queries with Embedded Fields

If an embedded property sits on the root, root queries can select/filter on it. If it belongs only to a subtype, use a subtype query or `TREAT` where supported.

### 51.4. Test Migration Evolution

Adding a subclass, adding a field to an embeddable, or altering composite key components are major schema migrations; verify backward compatibility and test against legacy data.

---

# Part V — Common Pitfalls and Fixes

## 52. Anti-Patterns When Testing Composite Keys

### 52.1. Asserting Only the In-Memory ID Object

`stock.getId().equals(expected)` right after the constructor proves nothing about mapping.

### 52.2. @EmbeddedId Missing equals/hashCode

The entity may persist, yet Java collections and identity comparisons break—including test fixtures.

### 52.3. equals Using Only One Key Component

Mixes tenants sharing the same SKU.

### 52.4. ID Object Exposing Setters Mutated After Persist

Corrupts the identity map.

### 52.5. @IdClass Field Names/Types Mismatching Entity @Id

Provider bootstrap fails or behaves unexpectedly.

### 52.6. @MapsId Pointing to a Nonexistent Attribute Path

For example, `@MapsId("stockKey")` when the embeddable ID lacks `stockKey`.

### 52.7. Composite FK Using Only One @JoinColumn

The association may drop tenant scoping and point to the wrong parent.

### 52.8. Testing Duplicates in One EM Thinking It Tests DB PK

The provider catches the L1 identity collision prior to SQL.

### 52.9. Failing to Roll Back After Flush Failure

The transaction may be marked rollback-only or aborted.

### 52.10. Assuming H2 Collation Matches Production

Case/Unicode equality and uniqueness can differ.

---

## 53. Anti-Patterns When Testing Inheritance

### 53.1. Querying Only Concrete Subclasses

Does not prove polymorphic root queries return the right subclasses.

### 53.2. Ignoring Discriminator Values

`SINGLE_TABLE` can hydrate the wrong subtype if metadata and schema drift.

### 53.3. Mechanically Marking Subtype Fields NOT NULL in SINGLE_TABLE

Other subtypes lack values for that column.

### 53.4. Testing Only Root Rows in JOINED

The subtype table may be missing matching records.

### 53.5. TABLE_PER_CLASS Using Uncoordinated Local ID Generators

Polymorphic root identities can collide across concrete tables.

### 53.6. Querying @MappedSuperclass Like an Entity

`@MappedSuperclass` is not a JPA entity root.

### 53.7. Treating Java Class Name as the SQL Discriminator Without Mapping Contract

`@DiscriminatorValue` dictates values per metadata, never inferred from simple class names.

### 53.8. Testing Only Results While Ignoring Query Shapes

Large `JOINED`/`TABLE_PER_CLASS` hierarchies may return right answers slowly; add performance tests when needed.

### 53.9. Changing Inheritance Strategy Without Migrations

Auto-DDL tests pass while production schemas fail.

---

## 54. Anti-Patterns When Testing Value Objects

### 54.1. Using Identical Values for Two Embedded Addresses

Swapped column mappings go undetected.

### 54.2. Omitting @AttributeOverride on Two Same-Type @Embedded Fields

Causes duplicate columns or unexpected provider-specific naming.

### 54.3. Treating @Embeddable as Having Independent Entity Identity

You cannot call `em.find(PostalAddress.class, id)` under entity semantics.

### 54.4. Mutating Fields In-Memory Without Flush/Clear/Reload

Does not verify whether dirty checking persisted changes.

### 54.5. Assuming Embedded Nulls Always Materialize Identically

Providers/dialects differ; test against the real contract.

### 54.6. ElementCollection Set Missing equals/hashCode

Breaks duplicate detection and removal.

### 54.7. Calling persist Directly on Elements

`@ElementCollection` elements are not entities.

### 54.8. Treating Lists as Ordered Without Order Mapping

Databases do not preserve list ordering on their own.

### 54.9. Assuming AttributeConverter Runs Automatically on Every Mapping

ID/version/relationship/special mappings have restrictions.

### 54.10. Using BigDecimal.equals Without Considering Scale

Money `10.0` vs. `10.00` compare unequal under Java equality.

### 54.11. Treating Converter Encryption as Log-Safe Value Objects

Java objects can still hold plaintext PII in memory.

---

## 55. Sample Module Test Plan

| Test ID | Topic | Key setup | Assertion |
|---|---|---|---|
| CK-01 | StockId equality | Two instances, same tuple | Equal & identical hashCode |
| CK-02 | StockId tenant boundary | Same SKU, different tenant | Not equal |
| CK-03 | Embedded PK roundtrip | persist/flush/clear | find with new StockId |
| CK-04 | IDClass roundtrip | alternative mapping | find with ID class |
| CK-05 | DB PK uniqueness | TxA commits, TxB duplicates | Only one row committed |
| CK-06 | Shared SKU across tenants | Two tenants | Both valid |
| CK-07 | @MapsId | Stock and Movement | ID portion = FK |
| CK-08 | Composite FK | Missing parent | FK rejects |
| CK-09 | Concurrent insert | 2 tx/EM | No double commit |
| CK-10 | Query by key | JPQL nested ID paths | Expected rows |
| IN-01 | SINGLE_TABLE | Persist 2 subtypes | Discriminator/type/fields |
| IN-02 | Polymorphic root | Query Payment | Both subtypes |
| IN-03 | TYPE/TREAT | Subtype predicate | Correct types |
| IN-04 | JOINED | Root + child tables | Same PK, accurate data |
| IN-05 | TABLE_PER_CLASS | Concrete tables | Polymorphic query right |
| IN-06 | MappedSuperclass | Inherited basic fields | Read/write accurate |
| IN-07 | Optimistic version | Concurrent update | Conflict/rollback |
| VO-01 | Address equality | Two addresses, same fields | equals/hashCode |
| VO-02 | Two embeddeds | Billing != shipping | Columns not mixed |
| VO-03 | Replace address | Managed owner update | Reload accurate |
| VO-04 | Nullable embedded | null/non-null transitions | Persisted contract |
| VO-05 | Nested address | Nested embeddable | Right path/columns |
| VO-06 | ElementCollection add | Owner + 2 elements | 2 rows on reload |
| VO-07 | ElementCollection remove | Delete one element | DB rows accurate |
| VO-08 | ElementCollection composite owner | Same SKU, different tenant | No cross-tenant leak |
| VO-09 | Converter | EmailAddress normalization | DB + Java roundtrip |
| VO-10 | Money numeric equality | 10.0 vs 10.00 | Per domain rule |
| SYS-01 | Migrations | Target database | PK/FK/columns/indexes |
| SYS-02 | Transaction durability | Commit + new EM | Row persisted |
| SYS-03 | Rollback | Failed duplicate | No partial commits |
| SYS-04 | SQL shape | Fetch/queries | No unexpected N+1 |

### 55.1. Minimum Data Diversity Required

If every test uses one tenant, one subtype, and `billing == shipping`, actual coverage is weak regardless of test count.

### 55.2. Splitting Integration Tests into Suites

Run fast unit/mapping tests on every PR; cross-provider/database conformance and concurrency/performance tests can run on appropriate pipelines as long as risks remain tracked.

---

## 56. Practice Exercises

### Exercise 1 — StockId Equality

Should two independently constructed `StockId("shop-a","BOOK-JPA")` instances be equal?

**Hint:** Yes, when value semantics depend on both fields.

### Exercise 2 — Tenant Boundary

Do `StockId("shop-a","BOOK-JPA")` and `StockId("shop-b","BOOK-JPA")` share identity?

**Answer:** No.

### Exercise 3 — ID Mutation

Why avoid mutating `sku` inside an `@EmbeddedId` after persisting?

**Hint:** Persistent identity and `HashMap`/`HashSet` invariants.

### Exercise 4 — Find Before Flush

`em.find` returns the object just passed to `persist`. Has DB INSERT been proven?

**Answer:** Not yet; it may be the L1 managed instance.

### Exercise 5 — Flush vs. Commit

Does an error-free `em.flush` guarantee data is durable?

**Answer:** No; commit can still fail or roll back.

### Exercise 6 — EmbeddedId JPQL

Write a predicate filtering `StockId`'s `tenantId`.

**Hint:** `s.id.tenantId = :tenant`.

### Exercise 7 — IdClass JPQL

Write a predicate filtering tenant when the entity declares `@Id private String tenantId` directly.

**Hint:** `s.tenantId = :tenant`.

### Exercise 8 — IDClass Contract

Why must an `IDClass` declare fields matching entity ID attribute names and types?

**Hint:** JPA uses that class to represent composite identity.

### Exercise 9 — Composite PK

Can two Stock rows share a SKU across two tenants?

**Hint:** Yes, if the PK is `(tenant_id,sku)` and no other constraint forbids it.

### Exercise 10 — DB Duplicate

If two instances with the same ID are rejected in the same `EntityManager`, has the database PK been tested?

**Hint:** Not necessarily; test again across a fresh EM/transaction.

### Exercise 11 — @MapsId Name

What does `@MapsId("stockKey")` require?

**Hint:** The embeddable ID must declare a `stockKey` attribute corresponding to the derived key portion.

### Exercise 12 — Composite FK

`Movement` references `Stock` with a two-column PK. How many join columns are needed?

**Hint:** Two, mapping both tenant and SKU.

### Exercise 13 — Missing Parent

If `Movement` references a nonexistent `Stock`, what should happen when real FKs are enforced?

**Hint:** The DB rejects INSERT/commit per constraint timing.

### Exercise 14 — Race Insert

Two transactions concurrently pick `(shop-a,BOOK-JPA)`. What is the final safeguard?

**Answer:** The database composite `PRIMARY KEY` constraint.

### Exercise 15 — SINGLE_TABLE

How many tables store two `Payment` subclasses under `SINGLE_TABLE`?

**Answer:** One shared table for the hierarchy.

### Exercise 16 — Discriminator

Why test `CardPayment`'s `payment_kind`?

**Hint:** Root loads must instantiate the right concrete subtype.

### Exercise 17 — Subtype Column

Why can `bank_reference` be nullable under `SINGLE_TABLE`?

**Hint:** `CardPayment` does not use it.

### Exercise 18 — Polymorphic Query

Which subclasses can `select p from Payment p` return?

**Hint:** All mapped concrete subtypes matching the query.

### Exercise 19 — TYPE

What does `type(p) = CardPayment` filter on?

**Hint:** The runtime persistent subtype within the hierarchy.

### Exercise 20 — TREAT

Why is `treat(p as CardPayment).tokenReference` needed?

**Hint:** That field exists only on the subclass, not on root `Payment`.

### Exercise 21 — JOINED Schema

Where does persisting `CardPayment` under `JOINED` insert rows?

**Hint:** Both the root table and the subtype table, sharing the same primary key.

### Exercise 22 — JOINED Rollback

If the subtype INSERT fails after the root INSERT, what should the final committed outcome be?

**Hint:** Transaction rollback, leaving no partial root row if in the same transaction.

### Exercise 23 — TABLE_PER_CLASS

Why must ID generators consider the whole hierarchy?

**Hint:** Polymorphic identities/queries can collide across concrete tables if keys are generated improperly.

### Exercise 24 — MappedSuperclass

Can you query `from AuditedRecord` when it only carries `@MappedSuperclass`?

**Answer:** Not as an entity root.

### Exercise 25 — AccessType

Base uses field access; a subclass places an annotation on a getter without `@Access`. Risk?

**Hint:** The provider ignores or mis-maps the annotation; verify via SQL/readback.

### Exercise 26 — Embedded Values

Does `PostalAddress` have an independent persistent ID?

**Answer:** No, it is a value object persisted with its owner.

### Exercise 27 — Two Embedded Addresses

Which test catches billing and shipping columns being swapped?

**Hint:** Persist two distinct values, then flush/clear/reload.

### Exercise 28 — AttributeOverride

Does `name = "postalCode"` inside `@AttributeOverride` reference a Java property or SQL column?

**Answer:** The JPA attribute name, not the `postal_code` column name.

### Exercise 29 — Value Equality

Should two distinct `PostalAddress` instances with identical fields be equal?

**Hint:** Yes, under domain value semantics.

### Exercise 30 — Null Embedded

Should you assume all-null columns always materialize as `null` on every provider?

**Answer:** No, verify the runtime/provider contract.

### Exercise 31 — Replacement

You replace shipping address with a new object and only check the getter. Is that enough?

**Hint:** No; flush, clear, and reload.

### Exercise 32 — Mutable Embeddables

Does a provider always detect deep changes inside a mutable embeddable?

**Hint:** Test enhancement, mapping, and provider behavior.

### Exercise 33 — ElementCollection

Is `em.persist(new ContactMethod(...))` valid?

**Answer:** No, `ContactMethod` is not an entity.

### Exercise 34 — ElementCollection Set

Why does `ContactMethod` in a `Set` need `equals/hashCode`?

**Hint:** Duplicate detection and removal semantics.

### Exercise 35 — Collection Table

`CustomerProfile` declares `@ElementCollection Set<ContactMethod>`: which lifecycle owns the child table?

**Hint:** Owner value-collection lifecycle; no independent entity identity.

### Exercise 36 — Composite Collection Owner

`Stock` has key `(tenantId,sku)`. Is a collection join table with an FK only on `sku` safe?

**Hint:** No, it can mix tenants.

### Exercise 37 — Money

Is `BigDecimal("10.0").equals(BigDecimal("10.00"))` true?

**Answer:** False; define domain equality/normalization explicitly.

### Exercise 38 — Currency

Should `USD` and `usd` in `Money` represent the same value?

**Hint:** Decide in the domain and normalize early.

### Exercise 39 — Converter

Which directions must `AttributeConverter<EmailAddress,String>` tests cover?

**Hint:** Java→DB, DB→Java, null, normalization, and query parameters.

### Exercise 40 — Converter and @Id

Should you assume `@Convert` works identically on ID, version, and relationship fields?

**Answer:** No; JPA and providers impose limitations.

### Exercise 41 — @DataJpaTest Rollback

A test passes in a transaction and rolls back automatically. Has post-commit durability been tested?

**Answer:** Not yet.

### Exercise 42 — Testcontainers

Why is PostgreSQL Testcontainers helpful when production runs PostgreSQL?

**Hint:** Schema, dialect, constraint, and locking behavior match the target far closer than H2.

### Exercise 43 — H2 Collation

Does case-insensitive SKU behavior on H2 prove production behaves identically?

**Hint:** No.

### Exercise 44 — Unique PK Constraint

Seeing `@EmbeddedId` alone—does that guarantee the DB defines the right composite PK?

**Answer:** No; inspect migrations and schema.

### Exercise 45 — Constraint Failure

After a duplicate PK flush exception, should you keep querying inside that same transaction?

**Hint:** Not by default; roll back first, then verify in a fresh context.

### Exercise 46 — Concurrency

Is sharing one `EntityManager` across two threads to test a race valid?

**Answer:** No; each thread needs its own EM/tx.

### Exercise 47 — Polymorphic Results

Does a query without `ORDER BY` guarantee returning rows in insertion order?

**Answer:** Not guaranteed.

### Exercise 48 — Versioned Embedded Changes

Two transactions modify two different embedded groups on the same stale owner version.

**Hint:** Expect an optimistic conflict; test transaction isolation.

### Exercise 49 — Root/Subtype Migration

When adding a subclass to `SINGLE_TABLE`, what schema aspects need attention?

**Hint:** Discriminator, subtype columns/nullability, constraints, and backward compatibility.

### Exercise 50 — Synthesis

Design a test suite for `Stock + Movement + Payment + CustomerProfile`; select the 10 most critical cases.

**Hint:** Composite key equality, PK roundtrip, uniqueness, `@MapsId` FK, polymorphic root, subtype roundtrip, two embedded overrides, value replacement, element collection reload, and DB migrations/commit checks.

---

## 57. Implementation Checklist

Before treating a complex mapping as stable:

- [ ] ID class has a no-arg constructor, implements `Serializable`, and implements accurate `equals/hashCode`.
- [ ] Composite key equality uses **all** key components.
- [ ] ID fields are never mutated during the managed entity lifecycle.
- [ ] Key normalization aligns with DB collation and uniqueness.
- [ ] `@EmbeddedId` round-trips accurately after flush/clear.
- [ ] `@IdClass` field names/types match entity IDs.
- [ ] JPQL paths to composite IDs are valid.
- [ ] Schema defines the `PRIMARY KEY` across the right columns.
- [ ] DB blocks duplicate composite keys in fresh transactions.
- [ ] Same SKU across different tenants is allowed per business scope.
- [ ] Composite FKs declare all join columns.
- [ ] `@MapsId` targets the exact ID attribute / derived key portion.
- [ ] Parent/child persist ordering and cascade are correct.
- [ ] Missing parents are rejected by FK if required by design.
- [ ] Concurrency tests use independent EMs/transactions.
- [ ] Inheritance strategy is explicit and backed by migrations.
- [ ] `SINGLE_TABLE` discriminator and nullable subtype columns are valid.
- [ ] Root queries return the right concrete subtypes.
- [ ] `TYPE`/`TREAT` query behavior works on the target provider.
- [ ] `JOINED` root/subtype rows share the exact PK and FK.
- [ ] `TABLE_PER_CLASS` ID generator suits the polymorphic hierarchy.
- [ ] `@MappedSuperclass` is not queried as an entity root.
- [ ] Inherited access types/overrides work upon reload.
- [ ] Optimistic version conflicts are tested if the hierarchy supports writes.
- [ ] Embeddable `equals/hashCode` follows value semantics.
- [ ] Same-type embedded pairs declare explicit `AttributeOverrides`.
- [ ] Embedded null and partial-null cases are specified.
- [ ] Replacement embeddables persist via dirty checking.
- [ ] Nested embedded paths map to the right columns.
- [ ] `ElementCollection` add/remove/replace/reload work properly.
- [ ] Set equality and collection ordering semantics are accurate.
- [ ] Composite-owner `ElementCollection` joins both tenant and key.
- [ ] Converters are tested in both directions plus null/normalization.
- [ ] Money/BigDecimal equality and precision are defined.
- [ ] Target database is used for portability-sensitive tests.
- [ ] Migrations/schemas include expected PK/FK/columns/indexes.
- [ ] Flush and clear are applied when verifying DB reads.
- [ ] Commit + fresh EM are tested when verifying durability.
- [ ] Persistence failures are rolled back without reusing corrupted contexts.
- [ ] Regression tests cover both correctness and query/transaction behavior.
- [ ] Fixtures avoid real personal data unless needed.
- [ ] Test suite is order-independent and never writes to shared DBs.

## 58. Quick Reference Table

| Need | Approach |
|---|---|
| Test `@EmbeddedId` | persist → flush → clear → find with new ID |
| Test `@IdClass` | Matching ID class names/types + find/reload |
| Test equality | `equals/hashCode`, `HashMap`, tenant boundary |
| Test duplicate composite PK | Commit row A; Tx B INSERTs duplicate; rollback |
| Test composite FK | Complete `@JoinColumns`; DB FK schema |
| Test `@MapsId` | Derived ID portion matches parent key |
| Test key immutability | API forbids mutation; state independent of mutation |
| Test JPQL EmbeddedId | `s.id.tenantId`, `s.id.sku` |
| Test inherited root | Query `from Payment` returns subtypes |
| Test `SINGLE_TABLE` | Discriminator, subtype fields, root reload |
| Test `JOINED` | Root + subtype rows, identical PK |
| Test `TABLE_PER_CLASS` | Polymorphic UNION semantics, ID uniqueness |
| Test subtype predicates | JPQL `TYPE` / `TREAT` |
| Test `@MappedSuperclass` | Inherited fields mapped; no root entity query |
| Test `@Version` | Concurrent stale update / rollback |
| Test `@Embeddable` | Value equality + round-trip |
| Test two embedded fields | `@AttributeOverrides` + distinct fixtures |
| Test null embedded | Null/non-null transitions, provider behavior |
| Test value object replacement | Assign new VO, flush/clear/reload |
| Test `@ElementCollection` | Add/remove/replace, collection table |
| Test composite owner collection | Two join columns and two-tenant fixture |
| Test `@AttributeConverter` | Java→DB, DB→Java, null/normalized values |
| Test Money BigDecimal | Precision, domain scale/equality semantics |
| Test migration correctness | DB catalogs + real schema |
| Test SQL behavior | Generated SQL/statistics when performance-sensitive |
| Test commit durability | Transaction A commits, EM B reloads |
| Test rollback | Failed transaction leaves no partial committed state |
| Test target dialect | PostgreSQL/MySQL/Oracle/Testcontainers matching deployment |

## 59. Summary

1. **A composite key is a multi-component persistent identity**. Tests must check `equals/hashCode`, JPA mappings, DB PKs, and tenant scoping—not just Java ID objects.
2. **`@EmbeddedId` and `@IdClass` differ in representation**; test their corresponding JPQL paths, `find` IDs, and runtime schemas.
3. **`@MapsId` expresses derived identity**; attribute names and composite FKs must match accurately, or providers may mis-map or fail bootstrap.
4. **Never mutate a managed entity's primary key**; composite keys should be stable with immutable APIs.
5. **Entity inheritance must be tested per strategy**, especially `SINGLE_TABLE` discriminators, `JOINED` root/subtype tables, and `TABLE_PER_CLASS` polymorphic queries / ID generation.
6. **`@MappedSuperclass` is not an entity root**, even though it defines inherited persistent attributes.
7. **Test polymorphic JPQL**, including root queries, subtype queries, and `TYPE`/`TREAT` when used in real code.
8. **Value objects are tested by value rather than identity**, while verifying persistence round-trips via `@Embedded`/`@AttributeOverride`.
9. **Two embedded objects of the same type need distinct fixtures** to catch swapped columns and overrides.
10. **`@ElementCollection` follows the owner's lifecycle**, requiring tests on collection tables, add/remove, equality, ordering, and composite owner FKs.
11. **`AttributeConverter` needs bidirectional and real DB column tests**, not just Java value-type unit tests.
12. **Flush, clear, and fresh contexts/transactions expose database truth**. Flush is not commit; test commit/rollback behavior at the right boundaries.
13. **H2 cannot replace all target-database conformance tests**; migrations, constraints, collations, SQL dialects, and locking can differ.
14. **Test each invariant separately, then add a few end-to-end cases** to avoid monolithic, hard-to-diagnose tests.
15. **A sound mapping preserves correctness across persistence context resets, polymorphic inheritance queries, and domain-driven value updates.**

**Conclusion:** Testing composite keys, inheritance, and value objects in JPA requires going far beyond "persist without error." Verify identities in both Java and the database, confirm tables/columns/FKs are built properly, verify subclasses reload with the right concrete types through root queries, verify embedded values and collections round-trip accurately, and ensure transaction boundaries and migrations mirror the deployment environment. With well-structured suites and diverse fixtures, subtle mapping and lifecycle bugs are caught early before becoming real production data incidents.
