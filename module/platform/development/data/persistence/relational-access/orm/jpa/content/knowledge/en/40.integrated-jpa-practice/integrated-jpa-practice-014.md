# Acceptance Testing with Evidence of SQL, Transactions, and Data Correctness

A JPA system cannot be accepted solely with the answer **"it ran without errors"**. An endpoint can return HTTP 200 even when data never committed, a repository test can pass thanks to first-level caching, a migration can succeed while missing a constraint, and a listing page can return the right items using 101 SQL queries instead of a handful.

Especially in integrated practice, the deliverable is not just Java source code. Reviewers need **auditable, verifiable evidence** answering:

- What SQL was actually sent to the database?
- Does the real schema contain the exact tables, columns, indexes, and constraints?
- Which changes committed, and which rolled back?
- Could two concurrent transactions drive inventory negative or overwrite state?
- Does JPQL respect tenancy, ordering, pagination, and business predicates?
- Did tests actually hit the database and catch the exact expected error class?
- Is there quantitative proof that the fetch plan avoids N+1 and latency stays within budget?
- When a test fails, is there enough detail to separate code, schema, infrastructure, and data bugs?

This lesson, **"Acceptance Testing with Evidence of SQL, Transactions, and Data Correctness"**, in the **Integrated Practice** chapter of **Data Persistence Relational Access ORM JPA**, builds a **traceable acceptance package** for order placement and stock reservation—from business requirements through Java/JPA, SQL, transactions, database constraints, integration tests, and operational telemetry.

Examples illustrate with Java 17+, Jakarta Persistence 3.x, PostgreSQL, JUnit 5, Testcontainers, and Flyway, with Spring Data JPA sections marked explicitly. You are not locked into these specific tools: the acceptance principles apply across JPA providers and relational databases, adjusting SQL dialects, locking, transaction managers, and exception types accordingly.

**Completion criterion:** every acceptance criterion must pair with **an explicit verification check, captured output evidence, and a clear pass/fail verdict**—never vague hand-waving.

---

## 1. JPA Acceptance Differs from Smoke-Testing Startup

Suppose code runs:

```java
PurchaseOrder order = repository.save(newOrder);

assertNotNull(order.getId());
```

The test passes, yet proves none of the following:

1. Order committed.
2. OrderLines were inserted.
3. Inventory decremented.
4. All writes shared **the same transaction**.
5. An error after deducting inventory rolls back both Order and Inventory.
6. Duplicate `orderNo` entries are rejected.
7. Tenant A cannot read Tenant B's orders.
8. Two concurrent requests cannot oversell stock.
9. List queries avoid N+1 selects.
10. Production schemas enforce all constraints.

IDs can be assigned before commit, and `save` may operate strictly inside the persistence context. Hence **"a green test" proves only what that test genuinely observed**.

## 2. Three Minimum Categories of Evidence

An acceptance dossier needs three core groups:

| Category | What Must Be Proven | Example Evidence |
| --- | --- | --- |
| **SQL / Schema** | JPA emits intended SQL; DB structure matches spec | Masked SQL logs, catalog queries, migration history, execution plans |
| **Transactions** | Commit, rollback, visibility, and locking work properly | Transaction tests, fresh-context JDBC read-backs, optimistic conflict tests |
| **Correctness** | Business invariants and query contracts hold | JUnit assertions, negative DB constraint tests, reconciliation queries |

A fourth group often essential in production is **performance and operations**: SQL counts, execution plans, API latency, connection pools, lock waits, and observability metrics.

## 3. Traceability Chain from Requirements to Evidence

```text
Business requirement
       │
       ▼
Acceptance criterion (AC-ID)
       │
       ▼
Domain invariant / expected result
       │
       ▼
Java/JPA implementation
       │
       ▼
Generated SQL and schema constraints
       │
       ▼
Integration test / concurrency scenario
       │
       ▼
Evidence: SQL, DB state, assertions, metrics
       │
       ▼
PASS / FAIL / BLOCKED with reproducible details
```

An unverified criterion must never be marked passed simply because unrelated tests succeeded.

## 4. Principles for Evaluating Evidence

**Good evidence** shares these properties:

- **Bound to a specific criterion:** clear which AC-ID it proves.
- **Reproducible:** records app version, DB version, and fixture ID.
- **Observed at the right layer:** DB constraints tested at the DB layer; transactions verified across real commit/rollback boundaries.
- **Includes negative cases:** deliberately provokes invalid input to prove rejection.
- **Independent:** never confuses L1 cache with committed DB state.
- **Clearly scoped:** never mislabels PostgreSQL-specific behavior as universally portable.
- **Scrubbed of sensitive data:** masks passwords, credentials, PII, and unneeded payloads.
- **Explicit outcome:** expected vs. actual, pass/fail, root cause, owner.

"No exception thrown" is merely an observation—it never proves business correctness by itself.

---

## 5. Practice Context: Order Placement and Stock Reservation

A multi-tenant system lets customers order a quantity of a product. When placing an order:

1. Verify valid tenant and existing product.
2. Verify positive quantity.
3. Prevent overselling inventory.
4. Deduct `availableQuantity`.
5. Create an Order with one OrderLine.
6. Compute `totalAmount = quantity × unitPrice`.
7. Mark the Order confirmed.
8. Commit Order and Inventory in the **same transaction**.
9. If any step fails, persist zero partial state.
10. Block creating two Orders sharing `(tenantId, orderNo)`.

To keep JPA testing focused, the walkthrough handles **one product per order**. Final exercises expand to multi-product orders, lock ordering, and distributed idempotency.

### Aggregate and Persistence Flow

```text
Command: PlaceOrder(tenant, orderNo, inventoryItem, quantity)
                 │
                 ▼
         OrderApplicationService
                 │ transaction
       ┌─────────┴──────────┐
       │                    │
       ▼                    ▼
 InventoryItem           PurchaseOrder
 (stock aggregate)       (order aggregate)
 availableQuantity         totalAmount, state
 version                   version
                            │
                            ▼
                         OrderLine
                         productCode, quantity,
                         unitPrice
       │                    │
       └─────────┬──────────┘
                 ▼
          One database commit
          or one rollback
```

`InventoryItem` and `PurchaseOrder` are distinct aggregate roots, yet this use case needs a **single local DB transaction** because both tables live in the same primary database under one transaction manager. If Inventory lived in a separate microservice, JPA transactions would never cover HTTP calls—requiring saga/outbox/idempotency workflows and a different consistency contract.

## 6. Write Business Invariants Before Code

Explicit invariants:

- `quantity > 0`.
- `availableQuantity >= 0` after every committed reservation.
- Every OrderLine has `quantity > 0` and `unitPrice >= 0`.
- `totalAmount` equals the sum of Lines using `BigDecimal`.
- `orderNo` is unique per tenant.
- `tenantId` on Order and InventoryItem must match.
- Prevent mutating `CONFIRMED` Orders when workflows forbid edits.
- Every committed Order has at least one OrderLine.
- Order creation and Inventory debit commit or roll back atomically.
- Stale updates are caught per concurrency policy.
- Queries/listings enforce tenant scope and deterministic ordering.

**Java-layer correctness and database integrity reinforce each other.** Pre-DB validation yields clear user errors; database `UNIQUE`, `CHECK`, and `FK` constraints protect data even against non-ORM writers.

## 7. Sample Acceptance Criteria Matrix

| ID | Criterion | Required Evidence |
| --- | --- | --- |
| AC-01 | Valid order commits Order, Line, and Inventory deduction | Commit + JDBC read-back across all three tables |
| AC-02 | Invalid quantity creates zero changes | Domain negative test + DB verification |
| AC-03 | Insufficient stock creates zero Orders | Domain failure + rollback read-back |
| AC-04 | Failure after deducting stock rolls back everything | Fault injection + multi-table reconciliation |
| AC-05 | Unique `orderNo` within tenant | Catalog `UNIQUE` + duplicate SQLState test |
| AC-06 | Two tenants may share the same `orderNo` | Cross-tenant integration test |
| AC-07 | Queries never leak another tenant's Orders | JPQL + multi-tenant fixtures |
| AC-08 | DB `FK`/`CHECK` reject corrupt writes | Direct negative JDBC tests + SQLState |
| AC-09 | Two concurrent orders never oversell | Concurrency lock test + final stock invariant |
| AC-10 | Stale updates never overwrite Order | `@Version` conflict test |
| AC-11 | Paginated lists match deterministic sort | Multi-page fixtures + SQL order/limit evidence |
| AC-12 | No N+1 outside SQL budget | SQL counts scaling with N + DTO reads |
| AC-13 | Schema & migrations match mappings | Flyway history + catalog + Hibernate `validate` |
| AC-14 | Hot queries stay within performance budget | Actual plan, realistic workload, latency metrics |
| AC-15 | Tests are independent & CI-reproducible | Disposable DB + deterministic fixtures |

AC-14 requires a **project-defined budget**. Never invent a universal SLA across all environments; state lab targets as assumptions distinct from real SLOs.

## 8. Define Acceptance Criteria Upfront Before Implementing

Structure each AC spec cleanly:

```text
ID: AC-04
Given: stock item #77 available = 5; orderNo "PO-FAIL" absent
When: service deducts stock inside transaction
      then faults prior to commit
Then: committed database inventory remains 5
      and zero new purchase order / order line exists
Evidence:
  - Test class/method
  - SQL transaction trace (bind PII masked)
  - Independent fresh-connection read-back
  - Expected vs. actual values
Environment:
  - PostgreSQL version, Hibernate version, migration version
```

Avoid vague notes like **"rollback works"** without specifying which writes rolled back and where proof was observed.

---

## 9. PostgreSQL Schema for the Practice Lab

Example migration `V1__create_order_inventory.sql`:

```sql
CREATE TABLE inventory_items (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    product_code VARCHAR(64) NOT NULL,
    available_quantity INTEGER NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uq_inventory_tenant_product
        UNIQUE (tenant_id, product_code),
    CONSTRAINT ck_inventory_nonnegative_stock
        CHECK (available_quantity >= 0),
    CONSTRAINT ck_inventory_nonnegative_price
        CHECK (unit_price >= 0)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_no VARCHAR(64) NOT NULL,
    state VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uq_orders_tenant_no
        UNIQUE (tenant_id, order_no),
    CONSTRAINT ck_order_total_nonnegative
        CHECK (total_amount >= 0),
    CONSTRAINT ck_order_state
        CHECK (state IN ('DRAFT', 'CONFIRMED'))
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_code VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    CONSTRAINT ck_order_line_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_order_line_price
        CHECK (unit_price >= 0)
);

CREATE INDEX idx_orders_tenant_created_id
ON purchase_orders (
    tenant_id,
    created_at DESC,
    id DESC
);

CREATE INDEX idx_lines_order_id
ON order_lines(order_id);
```

Tenant-scoped `UNIQUE` permits identical `order_no` across two tenants while blocking duplicates inside one tenant. Inventory `CHECK` guards storage even against non-JPA writers.

Indexes shown are **query-pattern candidates**; inspect actual execution plans and write overhead before shipping indexes blindly.

## 10. Required Migration Evidence

Evidence for AC-13 includes:

```sql
SELECT installed_rank, version, description, success
FROM flyway_schema_history
ORDER BY installed_rank;
```

Catalog constraints:

```sql
SELECT
    c.conname,
    c.contype,
    pg_get_constraintdef(c.oid) AS definition,
    c.convalidated
FROM pg_constraint c
JOIN pg_class t ON t.oid = c.conrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public'
  AND t.relname IN (
      'inventory_items',
      'purchase_orders',
      'order_lines'
  )
ORDER BY t.relname, c.conname;
```

And indexes:

```sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename IN (
      'inventory_items',
      'purchase_orders',
      'order_lines'
  )
ORDER BY tablename, indexname;
```

Note: `pg_catalog` and `pg_indexes` are PostgreSQL-specific, and `flyway_schema_history` may live in a configured schema. **Collect evidence from the exact database and schema the application uses**, never a different local DB holding similarly named tables.

## 11. Hibernate `validate` Does Not Audit the Full Schema

Setting:

```properties
hibernate.hbm2ddl.auto=validate
```

verifies basic table/column mapping alignment, yet normally **skips verifying**:

- `CHECK` expressions.
- Composite `UNIQUE` rules.
- `FK` referential actions.
- Partial indexes.
- Trigger behaviors.
- Collations.
- Row-level security policies.
- Migration history.
- Sequence state.

Accepting AC-13 therefore demands **Flyway migration history, schema catalog verification, and targeted negative DB behavior tests**—clean startup under `validate` alone is never sufficient.

---

## 12. `InventoryItem` Entity with Optimistic Version

```java
package com.example.checkout;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected InventoryItem() {}

    public InventoryItem(
            Long id,
            Long tenantId,
            String productCode,
            int availableQuantity,
            BigDecimal unitPrice) {

        if (availableQuantity < 0) {
            throw new IllegalArgumentException(
                "Stock cannot be negative"
            );
        }
        if (unitPrice == null ||
                unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price cannot be negative"
            );
        }

        this.id = Objects.requireNonNull(id);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.productCode =
            Objects.requireNonNull(productCode);
        this.availableQuantity = availableQuantity;
        this.unitPrice = unitPrice;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        if (availableQuantity < quantity) {
            throw new InsufficientStockException(
                "Available stock is insufficient"
            );
        }

        availableQuantity -= quantity;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getProductCode() {
        return productCode;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public Long getVersion() {
        return version;
    }
}
```

Custom unchecked `InsufficientStockException`:

```java
package com.example.checkout;

public class InsufficientStockException
        extends RuntimeException {

    public InsufficientStockException(String message) {
        super(message);
    }
}
```

Real applications often pair domain error codes alongside messages for API mapping.

### Expected Evidence

With valid quantities, Inventory deducts and `version` increments at flush/commit per provider rules. With excessive quantities, the domain method rejects before mutating stock, and the transaction rolls back all work in the unit.

**`@Version` never replaces DB `CHECK` constraints**, and `CHECK` alone never stops lost updates when writers skip locking/version checks.

## 13. `PurchaseOrder` Aggregate Root Entity

```java
package com.example.checkout;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_no", nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(name = "state", nullable = false)
    private OrderState state = OrderState.DRAFT;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount = BigDecimal.ZERO;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            Long tenantId,
            String orderNumber,
            Instant createdAt) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.orderNumber =
            Objects.requireNonNull(orderNumber);
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    public void addLine(
            String productCode,
            int quantity,
            BigDecimal unitPrice) {

        ensureDraft();

        OrderLine line = new OrderLine(
            this, productCode, quantity, unitPrice
        );
        lines.add(line);
        totalAmount = totalAmount.add(line.lineTotal());
    }

    public void confirm() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Cannot confirm empty order"
            );
        }
        state = OrderState.CONFIRMED;
    }

    private void ensureDraft() {
        if (state != OrderState.DRAFT) {
            throw new IllegalStateException(
                "Confirmed order is immutable"
            );
        }
    }

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getOrderNumber() { return orderNumber; }
    public OrderState getState() { return state; }
    public Instant getCreatedAt() { return createdAt; }
    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
    public Long getVersion() { return version; }
}
```

Enum:

```java
public enum OrderState {
    DRAFT,
    CONFIRMED
}
```

Added line calculation and root state validation. Production invoicing adds currency, taxes, discounts, and rounding policies—kept minimal here so never mistake this for complete production billing logic.

## 14. Owned Child Entity `OrderLine`

```java
package com.example.checkout;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    OrderLine(
            PurchaseOrder order,
            String productCode,
            int quantity,
            BigDecimal unitPrice) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (unitPrice == null ||
                unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must be nonnegative"
            );
        }

        this.order = Objects.requireNonNull(order);
        this.productCode =
            Objects.requireNonNull(productCode);
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public BigDecimal lineTotal() {
        return unitPrice.multiply(
            BigDecimal.valueOf(quantity)
        );
    }

    public Long getId() { return id; }
    public String getProductCode() { return productCode; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
```

`cascade = ALL` and `orphanRemoval = true` match `OrderLine`'s exclusive ownership by `PurchaseOrder`. Never apply cascade `REMOVE` to independent aggregates like `Product`, `Customer`, or `InventoryItem`.

## 15. Schema and Entities Must Align—Yet Are Not the Same Thing

`@Column(nullable=false)` is ORM metadata; **the DB constraint must actually exist**. `@Version` enables managed optimistic locking; **bulk JPQL/native SQL bypasses it unless coded explicitly**. `@OneToMany(cascade=ALL)` models lifecycle ownership; **SQL foreign keys guard referential integrity**.

An evidence mapping table:

| Invariant | Java / JPA | Database |
| --- | --- | --- |
| Positive quantity | `reserve` / `OrderLine` constructor | `CHECK` on quantity |
| Non-negative stock | `InventoryItem.reserve` | `CHECK` on `available_quantity` |
| Unique `orderNo` per tenant | Optional pre-check / error handling | `UNIQUE(tenant_id, order_no)` |
| Line must belong to Order | Owned child association | `FK order_id` |
| Versioned update | `@Version` | `version` column + provider SQL |
| Valid order total | `PurchaseOrder.addLine` | Non-negative `CHECK`; sum invariant tests |
| Tenant isolation | Repository predicate / authorization | Tenant columns, optional RLS |

Never try replacing multi-row invariants solely with `CHECK` constraints; keep domain rules, concurrency locks, and DB checks aligned.

---

## 16. Application Use Case: One Transaction for Order and Inventory

Implementation using a caller-owned Jakarta Persistence `RESOURCE_LOCAL` transaction boundary:

```java
package com.example.checkout;

import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class OrderPlacement {

    private final Clock clock;

    public OrderPlacement(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    // Caller must start an active transaction beforehand.
    public Long place(
            EntityManager em,
            Long tenantId,
            Long inventoryId,
            String orderNo,
            int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        InventoryItem stock = em.createQuery(
            "SELECT s FROM InventoryItem s " +
            "WHERE s.id = :id AND s.tenantId = :tenant",
            InventoryItem.class
        )
        .setParameter("id", inventoryId)
        .setParameter("tenant", tenantId)
        .setLockMode(LockModeType.PESSIMISTIC_WRITE)
        .getSingleResult();

        stock.reserve(quantity);

        PurchaseOrder order = new PurchaseOrder(
            tenantId,
            orderNo,
            Instant.now(clock)
        );

        order.addLine(
            stock.getProductCode(),
            quantity,
            stock.getUnitPrice()
        );
        order.confirm();

        em.persist(order);
        em.flush();

        return order.getId();
    }
}
```

Design notes:

- Caller holds one active transaction wrapping everything.
- `PESSIMISTIC_WRITE` serializes contended inventory checks and deductions.
- Query includes `tenantId` scoping.
- `stock.reserve` enforces and deducts on the **managed entity**.
- Order persists its child line via cascade.
- `em.flush()` surfaces SQL/constraint errors before returning—yet **is still not commit**.
- If commit fails, caller must roll back/close per contract and never treat the returned ID as persisted success.

In Spring, the caller is a `@Transactional` application service sharing the container-managed `EntityManager`.

## 17. Why Isn't `flush()` Proof of Commit?

Timeline:

```text
BEGIN
   │
SELECT inventory FOR UPDATE
   │
Java: stock.availableQuantity -= quantity
   │
JPA: persist(order), cascade line
   │
FLUSH
   │
SQL: INSERT purchase_orders
SQL: INSERT order_lines
SQL: UPDATE inventory_items ...
   │
   ├── COMMIT   → new rows & stock committed
   │
   └── ROLLBACK → Order & Lines vanish,
                  Inventory reverts to prior value
```

With `IDENTITY`, Hibernate often runs `INSERT` early during `persist` to obtain generated keys. Providers can reorder SQL differently; **transaction evidence must prove the final committed outcome**, not assumed SQL log order.

## 18. Transaction Helper for `RESOURCE_LOCAL` Tests

```java
static <T> T inTransaction(
        EntityManagerFactory emf,
        Function<EntityManager, T> work) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();
        T value = work.apply(em);
        tx.commit();
        return value;
    } catch (RuntimeException | Error failure) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;
    } finally {
        em.close();
    }
}
```

Requires `jakarta.persistence.*` and `java.util.function.Function`.

Wrapping `commit()` inside `try/catch` guarantees cleanup even on commit-time errors, and catching `Error` lets JUnit assertion failures inside callbacks roll back test state cleanly. On connection loss during `commit()`, remember outcomes can be unknown—requiring idempotency and read-back reconciliation rather than blind assumptions of rollback.

## 19. Reading Committed State Over an Independent Connection

Direct JDBC read-back helper:

```java
static int readAvailableStock(
        DataSource ds,
        long inventoryId) throws SQLException {

    String sql =
        "SELECT available_quantity " +
        "FROM inventory_items WHERE id = ?";

    try (Connection connection = ds.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(sql)) {

        statement.setLong(1, inventoryId);

        try (ResultSet rows = statement.executeQuery()) {
            if (!rows.next()) {
                throw new AssertionError(
                    "Missing inventory item: " + inventoryId
                );
            }
            return rows.getInt(1);
        }
    }
}
```

Import `javax.sql.DataSource` and `java.sql.*`.

Querying over a fresh primary connection under proper isolation eliminates L1 cache masking. Account for replication lag if reading replicas, and avoid reading inside a stale prior snapshot transaction.

## 20. Fresh `EntityManager` vs. Raw JDBC: Which Should You Use?

| Verification Target | Appropriate Observation Path |
| --- | --- |
| JPA mapping loads entity post-commit | Fresh `EntityManager` |
| Exact DB row/column committed values | Fresh JDBC connection |
| Lazy associations initialize properly | Open test `EntityManager` |
| `UNIQUE` / `FK` / `CHECK` exist & enforce | Negative JDBC SQL tests + catalog |
| L2 cache isn't masking real DB state | Raw JDBC or explicit cache policy checks |
| Spring service commit/rollback boundaries | Fresh transaction/context outside outer test TX |
| List queries use intended DTO projection | DTO query + SQL capture |
| Optimistic conflicts | Two EMs, separate TXs, fresh read-back |

You don't need raw JDBC for every assertion—match observation tools directly to **what must be proven**.

---

## 21. JUnit 5 + PostgreSQL Testcontainers Setup

Java SE fixture:

```java
@Testcontainers
class CheckoutAcceptanceIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private static EntityManagerFactory emf;
    private static DataSource dataSource;

    private static final Clock FIXED_CLOCK =
        Clock.fixed(
            Instant.parse("2026-01-02T03:04:05Z"),
            ZoneOffset.UTC
        );

    @BeforeAll
    static void start() {
        Flyway.configure()
            .dataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
            )
            .locations("classpath:db/migration")
            .load()
            .migrate();

        Map<String, Object> props = Map.of(
            "jakarta.persistence.jdbc.url",
            postgres.getJdbcUrl(),
            "jakarta.persistence.jdbc.user",
            postgres.getUsername(),
            "jakarta.persistence.jdbc.password",
            postgres.getPassword(),
            "jakarta.persistence.jdbc.driver",
            "org.postgresql.Driver",
            "hibernate.hbm2ddl.auto",
            "validate"
        );

        emf = Persistence.createEntityManagerFactory(
            "checkout-test", props
        );

        PGSimpleDataSource pg = new PGSimpleDataSource();
        pg.setURL(postgres.getJdbcUrl());
        pg.setUser(postgres.getUsername());
        pg.setPassword(postgres.getPassword());
        dataSource = pg;
    }

    @AfterAll
    static void stop() {
        if (emf != null) {
            emf.close();
        }
    }
}
```

Add `java.time.*`, `java.util.Map`, `jakarta.persistence.*`, JUnit, Testcontainers, Flyway, and PostgreSQL datasource (`PGSimpleDataSource`) imports. Close `emf` cleanly before the static container stops.

Place `src/test/resources/META-INF/persistence.xml` defining persistence unit `checkout-test` (`RESOURCE_LOCAL`) listing `InventoryItem`, `PurchaseOrder`, and `OrderLine`, with Flyway migrations in classpath `db/migration`.

**Never point destructive fixture cleanups at a production JDBC URL.**

## 22. Minimal Test Persistence Unit

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="checkout-test"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>com.example.checkout.InventoryItem</class>
        <class>com.example.checkout.PurchaseOrder</class>
        <class>com.example.checkout.OrderLine</class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property
                name="hibernate.hbm2ddl.auto"
                value="validate"/>
        </properties>
    </persistence-unit>
</persistence>
```

JDBC coordinates are injected programmatically during test bootstrap—never hard-code `localhost:5432` or production secrets into test XML.

In Spring Boot apps, let Spring wire `DataSource`, `EntityManagerFactory`, Flyway, and the transaction manager rather than spinning up a parallel `RESOURCE_LOCAL` factory that bypasses Spring repositories.

## 23. Explicitly Identifiable Test Fixtures

Seed helper:

```java
static void seedStock(
        EntityManagerFactory emf,
        long id,
        long tenantId,
        int available) {

    inTransaction(emf, em -> {
        em.persist(new InventoryItem(
            id,
            tenantId,
            "SKU-" + id,
            available,
            new BigDecimal("12.50")
        ));
        return null;
    });
}
```

Give each test isolated data or scoped resets:

- Shared static containers let test methods share one schema.
- Clean child tables before parent tables in `@BeforeEach` respecting FKs.
- Avoid global wipes if running test methods in parallel.
- Isolate IDs and tenant keys across test methods.
- Consider per-class or per-test schemas when strong isolation is needed.

Never tolerate tests that "pass after Test A, fail when run solo".

---

## 24. AC-01: Valid Order Commits Atomically

Given Tenant #7's Stock #77 with available quantity 10. Place `quantity = 3` under orderNo `ORD-001`. Expect:

- Committed stock drops to 7.
- Order `ORD-001` committed.
- Order owns exactly one line with `quantity = 3`.
- Total = `37.50`.
- Order state = `CONFIRMED`.
- Order, Line, and Inventory share the exact same transaction outcome.

Test template:

```java
@Test
void placingOrderCommitsOrderLineAndInventory() {
    seedStock(emf, 77L, 7L, 10);

    OrderPlacement useCase =
        new OrderPlacement(FIXED_CLOCK);

    Long orderId = inTransaction(
        emf,
        em -> useCase.place(
            em, 7L, 77L, "ORD-001", 3
        )
    );

    assertEquals(
        7, readAvailableStock(dataSource, 77L)
    );

    EntityManager reader = emf.createEntityManager();
    try {
        PurchaseOrder order =
            reader.find(PurchaseOrder.class, orderId);

        assertNotNull(order);
        assertEquals(
            OrderState.CONFIRMED,
            order.getState()
        );
        assertEquals(
            0,
            order.getTotalAmount().compareTo(
                new BigDecimal("37.50")
            )
        );
    } finally {
        reader.close();
    }

    // Add JDBC assertion confirming 1 line row where
    // order_id = orderId and quantity = 3.
}
```

**Never mark AC-01 fully passed until the concrete child-row JDBC assertion is implemented and passing**, since the criterion includes `OrderLine`.

### AC-01 Evidence Queries

```sql
SELECT id, tenant_id, order_no, state,
       total_amount, version
FROM purchase_orders
WHERE tenant_id = 7
  AND order_no = 'ORD-001';

SELECT l.order_id, l.product_code,
       l.quantity, l.unit_price
FROM order_lines l
JOIN purchase_orders o ON o.id = l.order_id
WHERE o.tenant_id = 7
  AND o.order_no = 'ORD-001';

SELECT id, tenant_id, product_code,
       available_quantity, version
FROM inventory_items
WHERE id = 77
  AND tenant_id = 7;
```

Capture prior fixture state (stock=10), transaction completion, actual row outputs, and assertions—never just an uncontextualized screenshot.

## 25. AC-02: Invalid Quantity

```java
@Test
void zeroQuantityDoesNotChangeData() {
    seedStock(emf, 78L, 7L, 10);

    OrderPlacement useCase =
        new OrderPlacement(FIXED_CLOCK);

    assertThrows(
        IllegalArgumentException.class,
        () -> inTransaction(
            emf,
            em -> useCase.place(
                em, 7L, 78L, "ORD-ZERO", 0
            )
        )
    );

    assertEquals(
        10,
        readAvailableStock(dataSource, 78L)
    );

    assertEquals(
        0L,
        countOrdersByNumber(dataSource, 7L, "ORD-ZERO")
    );
}
```

Parameterized JDBC helper `countOrdersByNumber`:

```java
static long countOrdersByNumber(
        DataSource ds,
        long tenantId,
        String orderNo) throws SQLException {

    String sql =
        "SELECT COUNT(*) FROM purchase_orders " +
        "WHERE tenant_id = ? AND order_no = ?";

    try (Connection c = ds.getConnection();
         PreparedStatement st = c.prepareStatement(sql)) {

        st.setLong(1, tenantId);
        st.setString(2, orderNo);

        try (ResultSet rows = st.executeQuery()) {
            rows.next();
            return rows.getLong(1);
        }
    }
}
```

**Checking the exception alone is never enough**; assert zero unintended database side effects afterward.

## 26. AC-03: Insufficient Stock

Given `available = 2`, attempting `quantity = 3`:

```java
@Test
void insufficientStockRejectsOrder() {
    seedStock(emf, 79L, 7L, 2);

    OrderPlacement useCase =
        new OrderPlacement(FIXED_CLOCK);

    assertThrows(
        InsufficientStockException.class,
        () -> inTransaction(
            emf,
            em -> useCase.place(
                em, 7L, 79L, "ORD-TOO-MUCH", 3
            )
        )
    );

    assertEquals(
        2,
        readAvailableStock(dataSource, 79L)
    );

    assertEquals(
        0L,
        countOrdersByNumber(
            dataSource, 7L, "ORD-TOO-MUCH"
        )
    );
}
```

Java validation stops invalid quantities before SQL runs, so **database `CHECK` constraints must still be verified independently** bypassing JPA.

## 27. AC-04: Fault Injection After Deducting Stock

Tests atomicity more cleanly than insufficient stock because persistence state actually mutates before faulting:

```java
static final class SimulatedFailure
        extends RuntimeException {}

@Test
void failureAfterStockUpdateRollsBackEverything() {
    seedStock(emf, 80L, 7L, 8);

    assertThrows(
        SimulatedFailure.class,
        () -> inTransaction(emf, em -> {
            InventoryItem stock =
                em.find(InventoryItem.class, 80L);

            stock.reserve(3);
            em.flush(); // Sends UPDATE inside transaction.

            throw new SimulatedFailure();
        })
    );

    assertEquals(
        8,
        readAvailableStock(dataSource, 80L)
    );
}
```

Extend with a fault hook after both `PurchaseOrder`/`OrderLine` and `InventoryItem` flush to verify zero partial writes survive across all three tables—using test-only collaborators or interceptors rather than polluting production domain entities with `forceFailure()` flags.

## 28. Advanced AC-04: Rollback After Flushing Order and Line

```java
@Test
void flushOfOrderAndStockStillRollsBack() {
    seedStock(emf, 81L, 7L, 8);

    assertThrows(
        SimulatedFailure.class,
        () -> inTransaction(emf, em -> {
            InventoryItem stock =
                em.find(InventoryItem.class, 81L);

            stock.reserve(3);

            PurchaseOrder order = new PurchaseOrder(
                7L,
                "ORD-ROLLBACK",
                Instant.now(FIXED_CLOCK)
            );

            order.addLine(
                stock.getProductCode(),
                3,
                stock.getUnitPrice()
            );
            order.confirm();

            em.persist(order);
            em.flush();

            throw new SimulatedFailure();
        })
    );

    assertEquals(
        8,
        readAvailableStock(dataSource, 81L)
    );
    assertEquals(
        0L,
        countOrdersByNumber(
            dataSource, 7L, "ORD-ROLLBACK"
        )
    );
}
```

Strengthen evidence further by verifying `order_lines` directly too. **Never inspect Java's `order` object post-rollback to infer DB state**—the in-memory object still holds its assigned ID and fields even after database rollback.

---

## 29. AC-05: Tenant-Scoped `UNIQUE` Must Be Enforced by the Database

Pre-checks like:

```java
if (!existsOrderNumber(tenantId, orderNo)) {
    createOrder(...);
}
```

allow concurrent inserts to slip through. Proof rests on the database constraint:

```sql
CONSTRAINT uq_orders_tenant_no
    UNIQUE (tenant_id, order_no)
```

Test steps:

1. Commit `ORD-DUP` under Tenant 7.
2. Attempt committing a second `ORD-DUP` under Tenant 7 with a distinct ID.
3. Assert a `UNIQUE`-specific failure.
4. Assert only one committed Order exists.
5. Assert inventory was not deducted by the rolled-back duplicate attempt.

## 30. Classify Failures via `SQLState` Instead of Catching Any `RuntimeException`

PostgreSQL helper:

```java
static boolean hasSqlState(
        Throwable failure,
        String expected) {

    Throwable current = failure;

    while (current != null) {
        if (current instanceof SQLException sql
                && expected.equals(sql.getSQLState())) {
            return true;
        }
        current = current.getCause();
    }
    return false;
}
```

Common PostgreSQL SQLStates:

| PostgreSQL SQLState | Meaning |
| --- | --- |
| `23505` | Unique violation |
| `23503` | Foreign-key violation |
| `23514` | Check violation |
| `23502` | Not-null violation |

JPA/Spring wraps `SQLException` inside `PersistenceException`, `RollbackException`, or `DataIntegrityViolationException`. Assert exact SQLState/constraint semantics rather than passing on any random `RuntimeException`.

## 31. AC-06: Two Tenants Sharing the Same Business Key

```text
Tenant 7: orderNo ORD-100
Tenant 8: orderNo ORD-100
```

Both must succeed under per-tenant uniqueness:

```sql
SELECT tenant_id, order_no, COUNT(*) AS n
FROM purchase_orders
WHERE order_no = 'ORD-100'
GROUP BY tenant_id, order_no
ORDER BY tenant_id;
```

Expect one row per tenant, while inserting a second `ORD-100` inside Tenant 7 throws unique violation `23505`. Multi-tenant fixtures catch overly broad `UNIQUE(order_no)` bugs immediately.

## 32. AC-07: Preventing Cross-Tenant Data Leaks

Repository query:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId " +
    "ORDER BY o.createdAt DESC, o.id DESC",
    PurchaseOrder.class
)
.setParameter("tenantId", tenantId)
.setMaxResults(pageSize)
.getResultList();
```

Seed matching order numbers in both Tenant 7 and Tenant 8. Assert:

- Tenant 7 receives strictly Tenant 7 Orders.
- Tenant 8 receives strictly Tenant 8 Orders.
- Tenant 8 IDs never appear under Tenant 7 queries.
- Point lookups (`findById`) always enforce tenant/authorization scoping too.
- Never pass `allMatch` over an accidentally empty list—assert non-empty expected results.

**Index considerations never excuse dropping tenant predicates.** Repository scoping gives defense in depth alongside role checks or DB RLS.

---

## 33. AC-08: Testing DB `CHECK` Constraints Independently of Java Validation

Because `InventoryItem.reserve` rejects negative stock in Java, tests going only through JPA never exercise `CHECK (available_quantity >= 0)`.

Run a raw JDBC negative test against a disposable DB:

```java
@Test
void databaseCheckRejectsNegativeInventory()
        throws SQLException {

    seedStock(emf, 82L, 7L, 5);

    SQLException failure = assertThrows(
        SQLException.class,
        () -> {
            try (Connection c = dataSource.getConnection();
                 PreparedStatement st =
                     c.prepareStatement(
                         "UPDATE inventory_items " +
                         "SET available_quantity = -1 " +
                         "WHERE id = ?")) {

                st.setLong(1, 82L);
                st.executeUpdate();
            }
        }
    );

    assertEquals("23514", failure.getSQLState());
    assertEquals(
        5,
        readAvailableStock(dataSource, 82L)
    );
}
```

Run strictly against disposable test databases—**never run intentional corrupt writes against production**.

## 34. AC-08: Independent `OrderLine` Foreign-Key Test

PostgreSQL:

```sql
INSERT INTO order_lines(
    order_id, product_code, quantity, unit_price
)
VALUES (9999999, 'SKU-MISSING', 1, 12.50);
```

Verify SQLState `23503`, zero orphan lines persisted, FK present and validated in catalog, and never leave constraints disabled after test scripts.

## 35. AC-08: `NOT NULL` and Type-Precision Checks

Verify:

- `tenant_id` non-null.
- `order_no` non-null and bounded to `VARCHAR(64)`.
- `quantity` positive.
- `total_amount` non-negative.
- `NUMERIC(14,2)` preserves scale and precision cleanly.
- `state` constrained to valid values.
- `created_at` preserves consistent UTC/timezone types.

Never convert monetary amounts to `double` for convenience—compare `BigDecimal` values cleanly:

```java
assertEquals(
    0,
    actualAmount.compareTo(
        new BigDecimal("37.50")
    )
);
```

Check scale and currency/rounding rules explicitly when required by domain contracts.

---

## 36. AC-09: Two Concurrent Requests Must Never Oversell

Given `available = 5`:

```text
Request A: reserve 4
Request B: reserve 4
```

Only one request may commit; final stock must equal `1` (never `-3`, and never two confirmed Orders off one deduction).

Use `PESSIMISTIC_WRITE` on the inventory row to serialize read–check–write inside the transaction, verified on the real target database for lock behavior, timeouts, deadlocks, and isolation semantics.

## 37. Concurrency Tests Require Explicit Coordination, Not `sleep`

Use:

- Two separate `EntityManager`s / physical connections.
- Two separate transactions.
- A barrier (`CountDownLatch` / `CyclicBarrier`) aligning concurrent start.
- `ExecutorService` and bounded `Future.get` timeouts.
- Explicit expected outcome classification.
- Fresh committed DB read-backs.
- Reliable thread/connection cleanup.

Never share one non-thread-safe `EntityManager` across threads, and never replace barriers with flaky `Thread.sleep(500)`.

## 38. Anti-Oversell Test Pseudocode

```java
// Setup: stock #90 available = 5.
// Two worker threads with independent EntityManagers/transactions.
//
// Barrier releases both workers simultaneously.
// Request A invokes place(..., "ORD-A", qty=4).
// Request B invokes place(..., "ORD-B", qty=4).
//
// Await both Futures with bounded timeout.
//
// Assert:
// - exactly one commit succeeded
// - peer threw InsufficientStockException
//   (or an approved concurrency conflict per policy)
// - committed stock #90 available = 1
// - exactly one committed Order (A or B, never both)
// - zero orphan OrderLines
// - zero suppressed DB CHECK failures
```

Pair with your project's real transaction helper, executor, latches, and cleanup. Always check **final committed DB state** (Order counts AND stock), not exception counts alone—a buggy transaction could commit Order B before throwing an unrelated error.

## 39. Lock Ordering for Multi-Product Orders

```text
Transaction A locks product 10 then 20
Transaction B locks product 20 then 10
```

deadlocks easily. Mitigate by sorting all inventory IDs ascending before locking:

```text
Sort inventory IDs ascending
Lock 10, then 20, then 30
Validate all quantities
Deduct all reservations
Persist Order and Lines
Commit
```

Keep deadlock detection and bounded retries ready (since DB index/FK locks can still cycle), and never hold row locks across network calls.

## 40. Atomic Conditional SQL `UPDATE` as an Alternative

```sql
UPDATE inventory_items
SET available_quantity = available_quantity - :qty,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND available_quantity >= :qty;
```

Affected rows `== 1` proves reservation; `0` means insufficient stock, missing row, or wrong tenant.

Remember trade-offs:
- Bypasses `InventoryItem.reserve()` and ORM callbacks.
- Leaves L1 persistence contexts stale.
- Must increment/check `version` explicitly.
- Order creation and inventory update must still share one transaction.
- Verify affected row handling and rollback atomically in tests.

---

## 41. AC-10: Optimistic Locking on `PurchaseOrder`

Given `@Version private Long version;`:

```text
EM A reads Order v0
EM B reads Order v0

A mutates and commits -> DB version becomes v1
B mutates stale state and flushes/commits -> conflict
```

Evidence needed:
- Generated SQL `UPDATE` includes the `version` predicate.
- One writer commits cleanly.
- The stale writer throws an optimistic conflict.
- Winner's committed state stays intact.
- Zero partial writes or loser outbox events survive.
- Any retry reloads state in a fresh context.

Presence of `@Version` annotation alone proves nothing without exercising stale concurrent updates.

## 42. Skeleton for Testing Stale Updates

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    emA.getTransaction().begin();
    emB.getTransaction().begin();

    PurchaseOrder a =
        emA.find(PurchaseOrder.class, orderId);

    PurchaseOrder b =
        emB.find(PurchaseOrder.class, orderId);

    // Invoke a valid domain mutation on both managed
    // instances; commit A first while B keeps stale version.

    emA.getTransaction().commit();

    assertThrows(
        RuntimeException.class,
        () -> {
            emB.flush();
            emB.getTransaction().commit();
        }
    );

} finally {
    if (emA.getTransaction().isActive()) {
        emA.getTransaction().rollback();
    }
    if (emB.getTransaction().isActive()) {
        emB.getTransaction().rollback();
    }
    emA.close();
    emB.close();
}
```

Notice this is a skeleton—add valid mutations on a mutable state (such as a `DRAFT` order) and assert specific `OptimisticLockException` / Spring conflict semantics (never generic `RuntimeException` that could pass on a missing table).

## 43. When Is `@Version` Insufficient on Its Own?

Watch out for:
- Bulk JPQL `UPDATE`/`DELETE`.
- Native SQL updates.
- Child collection edits not bumping root versions.
- External unversioned DB writers.
- Reusing stale detached entities on retry without reloading.
- Web APIs ignoring client `expectedVersion` from `GET`.
- Engine-specific isolation serialization conflicts.

Verify aggregate-wide concurrency guarantees end-to-end rather than assuming one annotation covers every path.

---

## 44. AC-11: Accurate JPQL Listings and Deterministic Sorting

Order summary projection:

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    Instant createdAt,
    BigDecimal totalAmount
) {}
```

JPQL:

```java
String jpql =
    "SELECT new com.example.checkout.OrderSummary(" +
    "o.id, o.orderNumber, o.createdAt, o.totalAmount" +
    ") FROM PurchaseOrder o " +
    "WHERE o.tenantId = :tenantId " +
    "ORDER BY o.createdAt DESC, o.id DESC";

List<OrderSummary> page = em.createQuery(
    jpql, OrderSummary.class
)
.setParameter("tenantId", tenantId)
.setFirstResult(offset)
.setMaxResults(size)
.getResultList();
```

Verifications:
- Seed ≥ 25 Orders in Tenant 7 and ≥ 5 in Tenant 8.
- Give multiple Orders identical `createdAt` values to exercise the `id DESC` tie-breaker.
- Fetch pages of size 10 and match exact expected ID sequences.
- Zero duplicates/gaps on static fixtures; zero Tenant 8 leaks.
- Inspect generated SQL `ORDER BY` and `LIMIT`/`OFFSET`.
- Zero collection `FETCH JOIN`s distorting pagination.

## 45. Distinct Acceptance Criteria for Offset vs. Keyset Pagination

Deep `OFFSET`:

```java
query.setFirstResult(200_000);
query.setMaxResults(20);
```

degrades even with indexes. Keyset pagination:

```sql
WHERE tenant_id = :tenantId
  AND (
      created_at < :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND id < :lastId
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT :size;
```

Verify cursors preserve tenant/filter/sort context, never skip/duplicate ties, handle nullable sort keys if present, protect internal cursor data, and use aligned indexes. Never conflate offset page-jumping with keyset next-cursor semantics.

## 46. AC-12: Quantifying N+1 Avoidance via SQL Counts

Measuring across `N = 1, 10, 30` orders with distinct customers:

```text
Naive lazy mapping:
N=1  -> 2 SQL
N=10 -> 11 SQL
N=30 -> 31 SQL

Fixed DTO projection / to-one JOIN FETCH:
N=1  -> 1 SQL
N=10 -> 1 SQL
N=30 -> 1 SQL
```

Use target SQL budgets realistic for your endpoint (including pagination counts where needed) while verifying payload size and latency.

### Preventing False SQL-Count Passes

- Seed fixtures in a prior committed transaction.
- Clear/close EMs before starting measurements.
- Measure across both repository call AND DTO mapping/serialization.
- Ensure L1/L2 caches stay controlled cleanly.
- Isolate JDBC counters per test instead of reading polluted parallel global `Statistics`.
- Assert DTO field accuracy alongside SQL counts.

## 47. Capturing Sanitized SQL Evidence

Record real measurements captured via DataSource proxies / P6Spy / Hibernate logs:

```text
AC-ID: AC-12
Test: OrderQueryIT.listDoesNotTriggerNPlusOne
Dataset: 30 Orders, 30 Customers
Observed statement count: 1 (example target)
SQL fingerprint: SELECT ... JOIN ...
Unexpected SELECT per customer: 0
Environment: PostgreSQL ..., Hibernate ...
Captured at: test execution ...
Result: PASS/FAIL
```

Populate only measured values from actual runs—never pass illustrative targets off as observed run outputs.

---

## 48. Generated SQL Is Essential Technical Evidence

Source JPQL alone hides runtime behavior triggered by `@EntityGraph`, `EAGER` links, Hibernate filters, dialect pagination, SQL casts, extra lazy selects, version predicates, and JDBC batching. Capture **real generated SQL** alongside **masked bind types/values**.

## 49. Recognizing Transaction Paths from SQL Traces

Expected semantic trace for order placement:

```text
BEGIN
SELECT ... inventory_items ... FOR UPDATE
INSERT INTO purchase_orders (...)
INSERT INTO order_lines (...)
UPDATE inventory_items
  SET available_quantity=?, version=?
  WHERE id=? AND version=?
COMMIT
```

Rollback trace:

```text
BEGIN
... DML statements ...
ROLLBACK
```

SQL traces document activity, yet **fresh DB read-backs remain mandatory** since logs can be sampled or truncated prior to commit/rollback.

## 50. Why Rollback SQL Traces Alone Are Insufficient

A `ROLLBACK` log entry might come from another pooled connection. Always correlate logs with test/correlation IDs, session/transaction IDs, application exceptions, and fresh multi-table DB read-backs.

## 51. Parameter Binding and Type Fidelity

Driver or ORM upgrades can subtly shift enum bindings (`ORDINAL` vs. `STRING`), `Instant` timestamps, `BigDecimal` scales, UUIDs, arrays/JSON, collations, or typed nulls—degrading query plans via implicit casts on indexed columns. Bind every parameter explicitly (never concatenate SQL strings) and check actual parameter types in logs/plans.

---

## 52. AC-14: Execution Plans as Evidence

PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    id, order_no, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = 7
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Capture scan type, index name, estimated vs. actual rows, filtered rows, buffer hits/reads, sorts/spills, planning/execution times, dataset scale, and warm vs. cold state. Never force "must see Index Scan" if a Seq Scan on a tiny table genuinely outperforms it. Remember `EXPLAIN ANALYZE` executes the statement—never run it carelessly over destructive DML on production.

## 53. Indexes for Listing Queries

For:

```java
"WHERE o.tenantId = :tenantId " +
"ORDER BY o.createdAt DESC, o.id DESC"
```

candidate PostgreSQL index:

```sql
CREATE INDEX idx_orders_tenant_created_id
ON purchase_orders(
    tenant_id,
    created_at DESC,
    id DESC
);
```

Evaluate additional selective predicates (such as `state`) carefully against write overhead and plan stats rather than creating redundant index permutations.

## 54. Tying Latency Budgets to Realistic Workloads

Example specification template:

```text
GET /orders:
  Dataset >= 1 million Orders
  Representative tenant skew distribution
  Concurrency: 20 clients
  Page size: 20
  P95 target = project-defined
  SQL count budget = project-defined
  DB CPU/IO budget = measured against baseline
```

Never fabricate P95 numbers—capture multi-run baselines on representative volume with matched parameters and resource monitoring.

---

## 55. Spring `@Transactional` Transaction Outcomes

Spring service wrapper:

```java
@Service
public class CheckoutService {

    private final OrderPlacement placement;
    private final EntityManager entityManager;

    public CheckoutService(
            OrderPlacement placement,
            EntityManager entityManager) {
        this.placement = placement;
        this.entityManager = entityManager;
    }

    @Transactional
    public Long place(
            Long tenantId,
            Long inventoryId,
            String orderNo,
            int quantity) {

        return placement.place(
            entityManager,
            tenantId,
            inventoryId,
            orderNo,
            quantity
        );
    }
}
```

**Acceptance point:** Spring commits after the service method body exits via the AOP proxy; test through the real Spring proxy (avoiding self-invocation) and verify committed rows from a fresh context/transaction afterward.

## 56. `@DataJpaTest` Does Not Test Commits by Default

Because `@DataJpaTest` rolls back each test transaction automatically, `save` + `findById` passes without ever committing. To prove commit semantics, end the test transaction explicitly (`TestTransaction.flagForCommit(); TestTransaction.end();`), use `TransactionTemplate` with `NOT_SUPPORTED`, or write service integration tests without an outer `@Transactional`, followed by fresh read-backs—while cleaning up committed rows so tests stay isolated.

## 57. `REQUIRES_NEW` and Test Cleanup

An inner `REQUIRES_NEW` transaction commits independently and survives an outer test rollback—requiring explicit verification, separate cleanup, and schema isolation. Conversely, accidentally putting `REQUIRES_NEW` inside an Order+Inventory flow breaks AC-01/AC-04 atomicity.

## 58. Checked Exceptions and Spring Rollback Rules

Spring defaults to rolling back unchecked `RuntimeException`/`Error` and committing checked exceptions unless configured (e.g., `@Transactional(rollbackFor = IOException.class)`). Test committed database state explicitly rather than guessing from exception classes.

---

## 59. Keep Data Assertions Independent of First-Level Caching

Reading via the same writing `EntityManager` before closing masks rollbacks and uncommitted writes via the L1 map. Always close the writing context and open a fresh reader context or raw JDBC connection to prove database durability.

## 60. Rollbacks Never Undo Java Object Setters

After `stock.reserve(3); em.flush(); tx.rollback();`, `stock.getAvailableQuantity()` still holds `7` in memory even while the database reverted to `10`. Always discard failed contexts and read back from the database.

## 61. Connection Drops at `COMMIT` Produce Unknown Outcomes

```text
Client sends COMMIT
DB commits cleanly
Connection drops before ACK returns
Application receives an exception
```

Never assume `exception == guaranteed rollback`. Recovery requires stable idempotency keys, fresh read-back verification before retrying inserts/payments, and logging uncertain outcomes.

---

## 62. Acceptance Evidence Matrix Template

| AC | Test Name | Evidence ID | Expected | Actual | Status |
| --- | --- | --- | --- | --- | --- |
| AC-01 | `placingOrderCommits...` | E-TXN-01 | Stock=7, Order+Line=1 | *Fill after test run* | Pending |
| AC-04 | `flushOfOrderAndStock...` | E-TXN-04 | Stock=8, Order=0 | *Fill after test run* | Pending |
| AC-05 | `duplicateOrderNo...` | E-DB-05 | Unique violation | *Fill after test run* | Pending |
| AC-09 | `concurrentOrders...` | E-CONC-09 | One commit, stock=1 | *Fill after test run* | Pending |
| AC-12 | `listDoesNotNPlusOne` | E-SQL-12 | Within SQL budget | *Fill after measuring* | Pending |
| AC-13 | `schemaMatches...` | E-DDL-13 | Version & schema valid | *Fill after check* | Pending |

This table is a **template**—switch `Pending` to `PASS` only after executing the test in the target environment and archiving its evidence.

## 63. Evidence Artifact Directory Structure

```text
acceptance-evidence/
├── README.md
├── environment.json
├── criteria-matrix.md
├── schema/
│   ├── flyway-history.txt
│   ├── columns.txt
│   ├── constraints.txt
│   └── indexes.txt
├── sql/
│   ├── place-order-sanitized.log
│   ├── order-list-sanitized.log
│   ├── sql-count.csv
│   └── explain-order-list.txt
├── transactions/
│   ├── commit-readback.txt
│   ├── rollback-readback.txt
│   └── concurrent-reservation.txt
├── data/
│   ├── order-line-counts.csv
│   ├── inventory-reconciliation.csv
│   └── tenant-isolation.txt
└── tests/
    ├── junit-results.xml
    └── coverage-summary.txt
```

Organize cleanly so every Evidence ID points to real sanitized artifacts—never containing raw passwords, tokens, PII, or unmasked production dumps.

## 64. Recording the Environment Manifest

```json
{
  "applicationVersion": "example-commit-sha",
  "javaRuntime": "version-from-test-run",
  "jpaApi": "version-from-dependency-lock",
  "ormProvider": "provider-and-version",
  "jdbcDriver": "driver-and-version",
  "database": "PostgreSQL version-from-runtime",
  "schemaMigration": "Flyway V1..Vn",
  "testProfile": "acceptance",
  "testDataset": "fixture-bundle-id",
  "executedAt": "timestamp-of-test-run",
  "runId": "ci-run-reference"
}
```

Populate every field dynamically from build lockfiles and actual runtime outputs.

## 65. Reports Must Document Failures Honestly Too

Example failure record:

```text
AC-09: FAIL
Expected:
  at most one Order confirmed for stock=5, qty=4+4
  final available=1
Actual:
  two Orders confirmed, final available=1
Diagnosis:
  business invariant violated despite non-negative stock
Evidence:
  test output, committed Order rows,
  inventory row, SQL/transaction traces
Owner:
  checkout backend
Next action:
  fix locking / atomic update, rerun full scenario
```

Hypothetical example showing why non-negative stock alone misses double-confirmed orders.

## 66. Distinguish `PASS`, `FAIL`, `BLOCKED`, `NOT RUN`, and `INCONCLUSIVE`

- **PASS:** check executed cleanly and actual evidence satisfies expected results.
- **FAIL:** check executed and actual results violated expectations.
- **BLOCKED:** could not execute for documented reasons (e.g., no Docker runtime on CI).
- **NOT RUN:** omitted from execution.
- **INCONCLUSIVE:** ran without decisive proof (e.g., ambiguous transaction boundaries).

Never promote `BLOCKED` or `NOT RUN` to `PASS` simply because unit tests passed.

---

## 67. SQL-to-Invariant Traceability Matrix

| SQL / DDL Evidence | Invariant / AC |
| --- | --- |
| `SELECT` Inventory with tenant predicate + lock clause | AC-03 / AC-09 |
| `INSERT` Order with tenant / `orderNo` | AC-01 / AC-05 / AC-07 |
| `INSERT` OrderLine with `order_id` FK | AC-01 / AC-08 |
| `UPDATE` Inventory with version check or atomic predicate | AC-09 |
| `BEGIN` / `COMMIT` + fresh read-back | AC-01 |
| `BEGIN` / `ROLLBACK` + fresh read-back | AC-04 |
| Catalog `UNIQUE(tenant_id, order_no)` | AC-05 |
| `CHECK available_quantity >= 0` | AC-08 |
| `ORDER BY createdAt DESC, id DESC`, `LIMIT` | AC-11 |
| SQL counts under representative N | AC-12 |
| Flyway history + constraints + indexes | AC-13 |

Keep explicit per-AC assertions even when a single SQL bug breaks multiple criteria.

## 68. Binding Evidence to Code Commits and Schema Versions

Stamp every artifact with git commit/tag, migration version/checksum, DB/provider/driver versions, fixture version, CI run ID, timestamp, SQL fingerprint, and AC-ID—preserving traceability safely via masked configs instead of leaking secrets.

## 69. Negative Tests Must Assert the Specific Failure Cause

Writing `assertThrows(RuntimeException.class, ...)` passes on missing tables, broken connections, or typos. Always verify exact `SQLState` (`23505`, `23503`, `23514`), specific domain/optimistic exceptions, and intact final DB state.

## 70. Order-Independent Tests

Eliminate hidden inter-test dependencies (`Test A` creates row 101 expected by `Test B`): give every test isolated setup/teardown, fresh EntityManagers, fixed `Clock`s, logged seeds, clean caches, and proper barriers instead of sleeps.

---

## 71. Schema Acceptance on Production-Like Databases

Flow using Flyway + PostgreSQL Testcontainers:

```text
Start disposable PostgreSQL
        │
        ▼
Apply source-controlled migrations
        │
        ▼
Bootstrap Hibernate (validate)
        │
        ▼
Catalog checks
        │
        ▼
Negative constraint tests
        │
        ▼
JPA CRUD/transaction tests
        │
        ▼
Performance smoke
```

Reproducibility from a completely clean database validates your entire environment pipeline.

## 72. Clean-Database Tests Alone Miss Upgrade Migrations

Testing `V1 → V2` (adding a `NOT NULL` backfilled column) only on an empty DB fails to test real legacy data backfilling. Always run `V1` → seed realistic rows → apply `V2` → verify backfilled values, valid constraints, entity mappings, and reads/writes cleanly.

## 73. Post-Migration Data Reconciliation

```sql
SELECT tenant_id, COUNT(*) AS orders,
       COALESCE(SUM(total_amount), 0) AS total
FROM purchase_orders
GROUP BY tenant_id;

SELECT COUNT(*) AS orphan_lines
FROM order_lines l
LEFT JOIN purchase_orders o
    ON o.id = l.order_id
WHERE o.id IS NULL;

SELECT tenant_id, order_no, COUNT(*)
FROM purchase_orders
GROUP BY tenant_id, order_no
HAVING COUNT(*) > 1;
```

Check row values and key totals rather than aggregate `COUNT(*)` alone (where one missing row and one duplicate cancel out), and align live checks against consistent snapshots or CDC watermarks.

## 74. Reconciling `totalAmount` Against `OrderLines`

On schemas without tax/discounts:

```sql
SELECT
    o.id,
    o.total_amount,
    COALESCE(
        SUM(l.quantity * l.unit_price),
        0
    ) AS computed_total
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
GROUP BY o.id, o.total_amount
HAVING o.total_amount IS DISTINCT FROM
    COALESCE(SUM(l.quantity * l.unit_price), 0);
```

Expect zero mismatched rows (adjust formula whenever taxes, discounts, or rounding rules apply).

## 75. Limits of Reconciling Inventory Solely from Current Orders

True ledger balance tracks:

```text
stock_after =
    stock_before
    - SUM(successfully reserved quantity)
    + SUM(released quantity)
    + SUM(received/restocked quantity)
```

In production systems with restocks, cancellations, returns, or manual adjustments, build a proper **inventory ledger** rather than assuming `stock_before - SUM(orders)` holds universally.

---

## 76. Categorizing Errors and Timeouts at the Right Layer

| Event | Valid Conclusion |
| --- | --- |
| Unique violation `23505` | DB rejected duplicate key |
| FK violation `23503` | DB rejected orphan reference |
| `CHECK` violation `23514` | DB rejected invalid constraint value |
| `OptimisticLockException` | Stale version conflict on JPA path |
| `LockTimeoutException` | Lock wait timed out per contract |
| `QueryTimeoutException` | Query exceeded deadline (not domain validation) |
| `ConnectionException` | Infrastructure outage |
| Bean Validation exception | Pre-DB input/entity validation blocked |
| `InsufficientStockException` | Domain invariant rejected |
| Unknown commit outcome | Needs read-back + idempotency (never assume rollback) |

Never map a lost DB connection to "Out of stock".

## 77. Operational Observability in Staging and Production

Monitor API percentiles/errors, SQL counts/slow queries, DB CPU/I/O, connection waits, transaction durations, lock waits/deadlocks, optimistic conflicts, constraint violations, replica lag, GC/hydration overhead, invariant violation counters, and active release/schema versions—all non-destructively.

## 78. Never Break Production Data During Acceptance Checks

Never run `flyway.clean`, `create-drop`, uncleaned invalid inserts, disabled FK/RLS flags, unmasked PII bind logs, destructive `EXPLAIN ANALYZE DELETE...`, or over-privileged test credentials against production.

---

## 79. Top 25 Acceptance Testing Mistakes

### Mistake 1: Demoing Only HTTP 200
Proves nothing about commits, rollbacks, concurrency, or schemas.

### Mistake 2: Submitting Only Source Code
Code shows design; acceptance demands runtime SQL/DB/test evidence.

### Mistake 3: Skipping Real Database Tests
Mocks ignore DB constraints and real transactions.

### Mistake 4: Treating `save()` Returning an ID as Committed
Generated IDs assign before commit completes.

### Mistake 5: Reading Back via the Writing `EntityManager` After `flush`
L1 cache hides true committed DB state.

### Mistake 6: Checking Java Object Fields After Rollback
Rollbacks leave mutated Java heap fields untouched.

### Mistake 7: Asserting Generic `RuntimeException`
Passes even on syntax errors or missing tables instead of proving `UNIQUE`/`CHECK`/concurrency rules.

### Mistake 8: Missing Multi-Tenant Fixtures
Leaves broken tenant filters and overly global `UNIQUE` keys undetected.

### Mistake 9: Sharing One `EntityManager` Across Concurrent Threads
Not thread-safe and misrepresents isolated transactions.

### Mistake 10: Asserting Only Non-Negative Stock in Concurrency Tests
Two orders can confirm while inventory drops only once.

### Mistake 11: Using `sleep()` to Orchestrate Races
Flaky and nondeterministic.

### Mistake 12: Treating `hibernate.hbm2ddl.auto=validate` as Full Schema Proof
Misses `CHECK`s, composite keys, indexes, and triggers.

### Mistake 13: Reconciling Only `COUNT(*)`
Missing + duplicate rows silently cancel out.

### Mistake 14: Ignoring SQL Counts as `N` Grows
Small datasets and warm caches mask N+1 selects.

### Mistake 15: Treating Index Existence as Performance Proof
Verify actual execution plans, latency, and workloads.

### Mistake 16: Benchmarking Without Baselines
Impossible to verify improvement or regression.

### Mistake 17: Labeling Rollback `@DataJpaTest` Runs as "Commit Verified"
Verify real transaction completions explicitly.

### Mistake 18: Assuming Outer Test Rollback Reverts `REQUIRES_NEW`
Inner committed work persists independently.

### Mistake 19: Auto-Retrying Every Exception Blindly
Unique conflicts aren't transient, and unknown commits require idempotency.

### Mistake 20: Order-Dependent Tests
Produces un-reproducible, fragile results.

### Mistake 21: Changing Enums/Scales/Timezones Without Migrated-Data Checks
Queries run cleanly while returning subtly corrupted values.

### Mistake 22: Missing Commit/Schema/DB Versions on Evidence Artifacts
Evidence cannot trace reliably to releases.

### Mistake 23: Copying Expected Outputs into Actual Columns
Unexecuted templates are zero evidence.

### Mistake 24: Storing Unmasked Production PII in Artifacts
Security violation unnecessary for technical proof.

### Mistake 25: Marking Unrun Criteria `PASS`
Maintain strict separation of `PASS`/`FAIL`/`BLOCKED`/`NOT RUN`/`INCONCLUSIVE`.

---

## 80. Exercise 1: Classifying Evidence

A test calls `repository.save(order)` and asserts `getId() != null`. Can this accept AC-01 commit behavior?

**Answer:** No. Verify transaction completion and fresh DB/JDBC read-backs across Order, Lines, and Inventory.

## 81. Exercise 2: Flushed Yet Uncommitted

`persist -> flush -> rollback` leaves an ID on the Java entity.

**Answer:** Zero committed rows survive after rollback; prove via fresh connection/context read-back.

## 82. Exercise 3: Java Validation vs. DB `UNIQUE`

A duplicate `orderNo` throws `IllegalArgumentException` in Java before reaching SQL.

**Answer:** Proves Java validation only, never DB `UNIQUE`. Pair with negative SQL/JDBC tests checking SQLState `23505`.

## 83. Exercise 4: Cross-Tenant `orderNo` Collision

Tenant 7 and Tenant 8 both submit `ORD-1`, hitting `UNIQUE(order_no)`.

**Answer:** Broken schema contract for multi-tenant uniqueness; replace with composite `UNIQUE(tenant_id, order_no)`.

## 84. Exercise 5: Rollback After Stock Deduction

Stock 8, deduct 3 inside TX, flush, throw exception, roll back.

**Answer:** Committed DB holds `8`, even though the stale Java object still holds `5`.

## 85. Exercise 6: Silent Double Confirmation

Stock 5, two requests of 4 each both confirm Orders (`available = 1`).

**Answer:** Fails AC-09 despite non-negative stock. Assert confirmed Order count alongside remaining inventory.

## 86. Exercise 7: Stale `@Version` Missing Conflict

Two EMs load the same version and both commit silently.

**Answer:** Inspect `@Version` mapping, `WHERE version = ?` SQL predicates, bulk DML bypasses, and isolation levels.

## 87. Exercise 8: Unexpected Lock Timeout

Concurrent test fails with lock timeout instead of `InsufficientStockException`.

**Answer:** Passes only if timeouts/retry semantics match approved acceptance policy and final DB state remains intact.

## 88. Exercise 9: Unstable Listing Sort

JPQL sorts only by `createdAt DESC` when timestamps tie.

**Answer:** Add unique tie-breaker `id DESC` and verify deterministic multi-page results.

## 89. Exercise 10: Linear SQL Growth

1 Order fires 2 SQLs; 30 Orders fire 31 SQLs.

**Answer:** Classic N+1; switch to DTO projections or fetch plans and measure across mapping/serialization too.

## 90. Exercise 11: Vacuous Stream Assertion

`orders.stream().allMatch(o -> o.tenantId == 7)` passes on an empty list.

**Answer:** Seed Tenant 7 fixtures and assert non-empty expected results alongside isolation checks.

## 91. Exercise 12: Missing DB Constraint

`@Column(nullable=false)` exists in Java yet DB accepts `NULL`.

**Answer:** ORM metadata never enforces DB integrity alone; inspect DDL catalog and fix migrations.

## 92. Exercise 13: Clean Migration, Skewed Numbers

V2 migration completes cleanly yet `totalAmount` has rounding drift on migrated orders.

**Answer:** Migration success doesn't replace reconciliation; compare row-level amounts against contract rounding rules.

## 93. Exercise 14: Slow Index Scan

`EXPLAIN` shows Index Scan yet takes 2 seconds.

**Answer:** Inspect actual rows scanned, buffer reads, filter selectivity, sort steps, and lock waits.

## 94. Exercise 15: Mismatched Baselines

Before measured 100 rows; after measured 10M rows.

**Answer:** Unfair comparison; normalize dataset volume and workload distribution.

## 95. Exercise 16: Spring Rollback Test

`@DataJpaTest` `saveAndFlush` passes and rolls back.

**Answer:** Commits remain untested; verify via explicit `TestTransaction`, `TransactionTemplate`, or non-transactional service ITs.

## 96. Exercise 17: Persistent `REQUIRES_NEW` Audit Row

Outer test rolls back while inner audit row persists.

**Answer:** `REQUIRES_NEW` committed independently; handle dedicated test assertions and cleanup explicitly.

## 97. Exercise 18: Stale L2 Cache Read

A fresh `EntityManager` returns stale data after a raw JDBC update.

**Answer:** Stale shared L2 cache; use JDBC read-backs or explicit cache eviction/invalidation tests.

## 98. Exercise 19: Same Total, Wrong Line Breakdown

Order total matches `37.50`, yet line shows `qty=1, price=37.50` instead of `qty=3, price=12.50`.

**Answer:** Always assert individual child line attributes alongside aggregate totals.

## 99. Exercise 20: Sequence Drift Post-Import

Imported rows leave `IDENTITY`/sequence counters behind max IDs, colliding on new inserts.

**Answer:** Verify sequence ownership and state alignment across migrations before enabling live writes.

## 100. Exercise 21: Untraceable Evidence Logs

SQL logs carry no commit SHA or migration version.

**Answer:** Record an environment manifest and CI run ID alongside every evidence bundle.

## 101. Exercise 22: Relying Solely on H2 Compatibility Mode

Running PostgreSQL lock/constraint tests only on H2.

**Answer:** Insufficient—run PostgreSQL integration tests via Testcontainers or staging PostgreSQL.

## 102. Exercise 23: Connection Drop After `COMMIT`

Application catches an exception even though DB committed.

**Answer:** Unknown commit outcome; query by stable business/idempotency key before retrying.

## 103. Exercise 24: Honest Status Reporting

AC-09 skipped because CI lacks Docker, while unit tests passed.

**Answer:** Report AC-09 as `BLOCKED`/`NOT RUN` with the documented blocker—never `PASS`.

## 104. Exercise 25: Complete Self-Acceptance Walkthrough

**Goal:** Produce a full evidence package covering order placement, stock reservation, and order listing.

**Steps:**
1. Define AC-01 through AC-15 matching real system contracts.
2. Start disposable PostgreSQL and run Flyway migrations.
3. Audit tables, columns, constraints, and indexes via catalog queries.
4. Seed multi-tenant inventory, orders, and edge-case fixtures.
5. Execute Order/Line/Inventory writes inside one transaction.
6. Commit and verify via fresh `EntityManager` and raw JDBC.
7. Test negative quantities, low stock, duplicate `orderNo`, and invalid FK/CHECK cases.
8. Inject post-flush failure and prove multi-table rollback.
9. Run concurrent latched reservation contention tests.
10. Run stale `@Version` update conflict tests.
11. Verify tenant-scoped JPQL, deterministic pagination, and DTO projections.
12. Measure SQL counts across scaling N.
13. Capture execution plans and latencies on representative datasets.
14. Archive sanitized evidence tied to code/schema/runtime versions.
15. Mark `PASS` strictly where executed evidence proves expectations met.

---

## 105. Ready-to-Use Acceptance Checklist

### A. Requirements and Environment

- [ ] Every business invariant has an Acceptance Criterion ID.
- [ ] Expected outcomes and negative test cases are explicitly defined.
- [ ] DB-specific checks run against disposable/production-like databases.
- [ ] JPA provider, JDBC driver, Java, and DB versions are recorded.
- [ ] Schema migrations run from versioned scripts.
- [ ] Test fixtures are isolated and order-independent.
- [ ] No production credentials used for destructive checks.
- [ ] Parallel tests never share unsafe global table wipes.

### B. SQL and Database

- [ ] Generated SQL captured post-mapping for key use cases.
- [ ] Parameter types verified and sensitive values masked.
- [ ] Tenant, authorization, and soft-delete filters evidenced.
- [ ] `ORDER BY`, limits, and pagination verified.
- [ ] SQL counts stay within N+1 budgets.
- [ ] To-many fetches never distort pagination or explode rows.
- [ ] Flyway/migration history verified.
- [ ] PK, `UNIQUE`, `FK`, `CHECK`, and indexes audited in catalog.
- [ ] Negative DB constraint tests assert exact `SQLState`/causes.
- [ ] Query plans, row counts, and buffers reviewed on representative workloads.

### C. Transactions and Concurrency

- [ ] Order, Lines, and Inventory mutate in one local transaction.
- [ ] Commits verified post-completion via fresh contexts/connections.
- [ ] `flush` never mistaken for `commit`.
- [ ] Rollbacks discard inserted Orders and Lines cleanly.
- [ ] Rollbacks revert stock deductions cleanly.
- [ ] Failures classified accurately by root cause.
- [ ] Faulted persistence contexts discarded rather than reused.
- [ ] Concurrent reservations cannot oversell.
- [ ] Concurrency tests isolate per-thread EntityManagers and connections.
- [ ] Optimistic conflicts reject stale writes per contract.
- [ ] Retries open fresh contexts and enforce idempotency.
- [ ] Lock timeouts and deadlocks tested and documented.
- [ ] Spring `@Transactional` / `@DataJpaTest` boundaries handled properly.

### D. Data Correctness

- [ ] Order totals match Lines per domain pricing formula.
- [ ] Committed inventory stays non-negative.
- [ ] Confirmed Order counts never violate stock limits.
- [ ] Zero duplicate business keys per tenant.
- [ ] Zero orphan `OrderLine` records.
- [ ] Zero cross-tenant visibility leaks.
- [ ] Timestamps, timezones, and `BigDecimal` rounding verified.
- [ ] ID sequences and version semantics verified.
- [ ] Migrations reconciled across keys, rows, and aggregates cleanly.

### E. Evidence Package

- [ ] Evidence IDs trace directly to AC IDs.
- [ ] Real test/SQL/catalog/plan artifacts archived safely.
- [ ] Expected, actual, and verdicts documented distinctly.
- [ ] Build commit, migration version, and CI run ID recorded.
- [ ] Failure logs retain enough context for debugging.
- [ ] Zero unmasked secrets or PII inside artifacts.
- [ ] Strict use of `PASS`/`FAIL`/`BLOCKED`/`NOT RUN`/`INCONCLUSIVE`.
- [ ] Zero unexecuted criteria marked `PASS`.
- [ ] Reviewers can reproduce the entire run from an empty DB.

This checklist is an **acceptance design tool**, not a claim that sample checks ran here—every check box in a real release links to recorded artifacts from an actual execution.

---

## 106. Final Acceptance Report Template

```markdown
# JPA Persistence Acceptance Report

## Release context
- Commit: <commit-sha>
- Java / JPA / ORM: <versions>
- Database / JDBC: <versions>
- Migration: <schema-version>
- Environment: <test-or-staging>
- Run ID: <ci-run-id>

## Acceptance summary
| AC | Expected | Actual | Status | Evidence |
|----|----------|--------|--------|----------|
| AC-01 | Order+Line and stock committed | ... | ... | E-TXN-01 |
| AC-04 | All changes rolled back on fault | ... | ... | E-TXN-04 |
| AC-05 | Duplicate same-tenant order rejected | ... | ... | E-DB-05 |
| AC-09 | No oversell | ... | ... | E-CONC-09 |
| AC-12 | SQL count under budget | ... | ... | E-SQL-12 |
| AC-13 | Schema and migration valid | ... | ... | E-DDL-13 |

## Findings and blockers
- ...

## Residual risks
- ...

## Decision
- PASS / CONDITIONAL / FAIL / BLOCKED
- Reviewer:
- Evidence location:
- Decision date:
```

Populate strictly with real measured results; never declare a blanket `PASS` while critical criteria failed or remain unrun.

## 107. Significance of Acceptance Testing in Integrated Practice

Successful JPA practice is not judged by sprinkling extra annotations or over-engineering generic repositories. It comes from proving a realistic end-to-end flow:

```text
Requirement
    ↓
JPA model + domain invariants
    ↓
Database migrations + constraints
    ↓
Transaction-aware application service
    ↓
SQL produced by ORM
    ↓
Commit / rollback / concurrency outcomes
    ↓
Correct data returned by JPQL queries
    ↓
Tests + SQL/DB evidence
    ↓
Acceptance decision
```

Collecting evidence forces practitioners to trace **Java objects → persistence context → SQL → database transaction → committed rows**, instead of trusting surface-level method calls.

## Conclusion

**Acceptance testing with SQL, transaction, and correctness evidence** bridges the gap between "JPA code that looks plausible" and "verified proof that data persists and queries accurately."

Core principles to keep:

- **Actual SQL** is what executes on the DB; JPQL, repository names, and annotations are merely design inputs.
- **Actual schemas** require proof via migration history, catalog queries, and negative constraint tests—not merely `hibernate.hbm2ddl.auto=validate`.
- **`persist()` and `flush()` are not `commit()`**. Transaction evidence demands verified completion plus fresh-context or raw JDBC read-backs.
- **Rollbacks never revert Java object fields**, so never assert committed state from in-memory heap attributes.
- **Business invariants**—no overselling, accurate totals, tenant isolation, and order uniqueness—must be proven across positive, negative, and concurrent scenarios.
- **`@Version`, pessimistic locks, unique constraints, and transaction boundaries** must be proven behaviorally, not merely spotted in source files.
- **N+1 prevention, pagination, and execution plans** demand quantitative evidence on representative fixtures.
- **Every AC needs real evidence and an honest verdict**: unrun tests are never `PASS`, and mocks never substitute for real DB integration tests.
- **Safety and reproducibility** underpin trustworthy acceptance: disposable DBs, zero leaked secrets, deterministic fixtures, and complete runtime/version manifests.

Formula to remember: **requirement → acceptance criterion → invariant → code + schema → actual SQL and transactions → independent assertion → evidence → pass/fail verdict**.

Mastering this discipline lets you prove not only that a JPA operation worked once, but **why it is correct, how far its guarantees hold, and which automated evidence will catch regressions on the next change**.
