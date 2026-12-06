# Building a Multi-Step Business Operation with Commit and Rollback

> **Chapter:** Integrated Persistence Practice  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — applying data modeling, schemas, SQL, indexes, transactions, isolation, concurrency control, and Java persistence boundaries to build a durable write workflow, test rollbacks, handle connection errors, and operate safely.

## Learning Objectives

After completing this practice lesson, learners can:

1. Decompose a business operation with **multiple dependent SQL statements** into invariants and a clear transaction boundary.
2. Design a schema with `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, and conditional updates preventing negative inventory.
3. Write a Java application using Spring JDBC and `@Transactional` to create an order, decrement available stock, record order lines, and write an outbox entry following **all-commit or all-rollback**.
4. Verify actual commits from a separate transaction/connection; inject faults at multiple checkpoints to prove no partial records or stock balances remain.
5. Explain how concurrent transactions, lock ordering, deadlocks, idempotency, and unknown commit outcomes affect multi-step operations.
6. Build a testing and operations checklist distinguishing PostgreSQL guarantees from effects on HTTP, message brokers, or external systems.

## 1. Problem: Placing a Multi-Item Order

A `POST /orders` API receives a customer request to order:

| Product | Order Quantity | Unit Price in PostgreSQL | Available Stock Before Order |
| --- | ---: | ---: | ---: |
| `product_id = 11` | 2 | 15.00 | 5 |
| `product_id = 22` | 1 | 25.00 | 4 |

If successful, the system must:

1. Insert an **order header** with a unique `request_id`.
2. Determine prices and stock from the **database**, never trusting client-supplied prices.
3. Deduct exactly 2 units of stock for product 11 and 1 unit for product 22.
4. Insert two **order lines** with quantity, locked-in price, and line total.
5. Record the total amount **55.00** on the order header.
6. Insert an `ORDER_RESERVED` event into the **transactional outbox** so a worker can send notifications after the transaction commits.

Upon success, remaining available stock must be **3** and **3**, respectively. If any step fails **before commit**, all balances and newly inserted records must revert to their original state.

This example only **reserves stock and creates the order in `RESERVED` state**, without collecting real payment. Payments through external gateways cannot be rolled back by a PostgreSQL transaction; adding payment requires a separate business workflow such as a saga, idempotency, and reconciliation.

### 1.1. Business Acceptance Criteria

| Invariant | What Must Hold After Every Finished Transaction |
| --- | --- |
| Inventory | `available_qty >= 0` for all products. |
| Atomicity | No `RESERVED` order exists that deducted stock for only one product or lacks order lines. |
| Order lines | At most one row per `(order_id, product_id)`; positive quantity. |
| Locked-in price | `unit_price` on each line comes from the authoritative source at reservation time, not the client payload. |
| Order total | `total_amount = SUM(quantity × unit_price)` across order lines. |
| Duplicate protection | One `request_id` maps to at most one order. |
| Outbox | Successful orders have an event dispatched post-commit; rolled-back orders leave no event. |
| Authorization | `customer_id` comes from the authenticated context, never trusting an arbitrary HTTP ID. |

**Do not check only the stock balance:** if a transaction deducts stock and forgets to insert the order, the stock number looks arithmetically valid while the business state is broken. You must verify **stock, order header, order lines, and outbox together**.

## 2. Where Does the Transaction Live in the Application?

High-level diagram:

```mermaid
flowchart TD
    A["HTTP request + authenticated customer"] --> B["Validate & canonicalize order lines"]
    B --> C["Spring service: BEGIN transaction"]
    C --> D["INSERT customer_order with UNIQUE request_id"]
    D --> E["Read/lock products in ascending product_id order"]
    E --> F["Conditional stock UPDATE + INSERT order_line"]
    F --> G["UPDATE total_amount"]
    G --> H["INSERT outbox event"]
    H --> I{"All steps succeeded?"}
    I -- "Yes" --> J["COMMIT"]
    I -- "No" --> K["ROLLBACK"]
    J --> L["Return order_id; worker processes outbox post-commit"]
    K --> M["Return business/technical error, leave no partial write"]
```

The **transaction boundary** sits at the *application service* coordinating one business use case; repositories execute component SQL statements through the same `DataSource`/transaction manager.

If each repository opens and commits its own transaction, “deducted stock 11 then failed deducting stock 22” leaves partial state behind. Conversely, never keep a transaction open across **non-PostgreSQL steps** such as payment HTTP calls, sending emails, or waiting for user confirmation.

### 2.1. What PostgreSQL Guarantees

A PostgreSQL transaction is designed to provide ACID properties within the scope of the DB and its configuration:

- **Atomicity:** SQL statements executed inside one transaction commit together or roll back together.
- **Consistency:** DB constraints remain enforced; business invariants not encoded in DB constraints still require proper Java logic.
- **Isolation:** how a transaction interacts with concurrent writers depends on isolation level, locks, and SQL statements.
- **Durability:** an acknowledged commit carries durability guarantees per PostgreSQL/WAL/storage settings. Never equate a Java method returning before the commit interceptor with the DB acknowledging the commit.

For this demo, use PostgreSQL `READ COMMITTED`, conditional stock updates, and locking product rows in a **consistent order**. There is no need to reflexively raise isolation to `SERIALIZABLE` when row/constraint invariants are properly protected; at the same time, understand the limits when expanding to multi-row invariants.

## 3. PostgreSQL Schema Design

The illustrative schema below uses `NUMERIC(18,2)` for money and `BIGINT` for quantities. This structure is solely for practice and is not a complete e-commerce system on its own.

```sql
CREATE TABLE catalog_stock (
    product_id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    available_qty BIGINT NOT NULL CHECK (available_qty >= 0),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0)
);

CREATE TABLE customer_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('RESERVED')),
    total_amount NUMERIC(18, 2) NOT NULL DEFAULT 0
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_line (
    order_id BIGINT NOT NULL
        REFERENCES customer_order(order_id),
    product_id BIGINT NOT NULL
        REFERENCES catalog_stock(product_id),
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(18, 2) NOT NULL CHECK (line_total >= 0),
    PRIMARY KEY (order_id, product_id),
    CHECK (line_total = quantity * unit_price)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES customer_order(order_id),
    event_type TEXT NOT NULL CHECK (event_type = 'ORDER_RESERVED'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ,
    UNIQUE (order_id, event_type)
);

CREATE INDEX ix_order_outbox_pending
ON order_outbox (created_at, event_id)
WHERE delivered_at IS NULL;

INSERT INTO catalog_stock
    (product_id, sku, unit_price, available_qty, active)
VALUES
    (11, 'P-011', 15.00, 5, TRUE),
    (22, 'P-022', 25.00, 4, TRUE);
```

### 3.1. What Does Each Constraint Protect?

| Component | Role |
| --- | --- |
| `catalog_stock.product_id PRIMARY KEY` | Each product ID identifies one stock row. |
| `available_qty CHECK >= 0` | Final safeguard preventing negative stock from being stored. |
| `customer_order.request_id UNIQUE` | Prevents the same request ID from creating two orders; pair with payload matching for idempotent APIs. |
| `order_line PRIMARY KEY(order_id, product_id)` | Prevents duplicate lines for the same product in one order. |
| `FOREIGN KEY` | Lines cannot reference nonexistent orders or products. |
| `CHECK(line_total = quantity × unit_price)` | Protects per-line arithmetic; does not by itself prove header total is right. |
| `outbox UNIQUE(order_id, event_type)` | Prevents recording the same event type twice for one order in this model. |

Several **cross-table** invariants (e.g., order total equals sum of lines, successful orders have an outbox row) cannot be declared via standard `CHECK` constraints alone. That is why order creation must be coordinated inside one transaction, combined with tests and reconciliation.

In production data, `customer_id` typically references a customer/tenant FK, and orders need payment/cancellation states, stock return policies, and ledgers. This lesson keeps scope narrow to prove transactional behavior before expanding.

## 4. Input: Accept Only Necessary Data from the Client

The client sends `request_id` and a list of products/quantities. Never accept client-determined `unit_price` or `total_amount`.

```json
{
  "requestId": "f764b48d-7d40-4cf0-9f9c-51f108d90d9c",
  "items": [
    {"productId": 11, "quantity": 2},
    {"productId": 22, "quantity": 1}
  ]
}
```

Java records representing the command:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

record ItemInput(long productId, long quantity) {}
record ReserveCommand(
    UUID requestId,
    long authenticatedCustomerId,
    List<ItemInput> items
) {}
record StockRow(
    long productId,
    BigDecimal unitPrice,
    long availableQty,
    boolean active
) {}
record ReservationReceipt(long orderId, BigDecimal totalAmount) {}
```

The name `authenticatedCustomerId` emphasizes that the service must obtain the ID from an authenticated principal/session, never blindly trusting an ID declared in the HTTP payload. In multi-tenant systems, extend keys and all queries by tenant while verifying per-product access/purchase permissions.

### 4.1. Normalizing the Item List Before Writing

Each product ID in a command appears at most once, with a bounded positive quantity. Sort product IDs in **ascending order** before acquiring locks so concurrent requests lock rows in a consistent order, reducing deadlock likelihood.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

final class ReserveValidation {
    private ReserveValidation() {}

    static List<ItemInput> normalized(ReserveCommand cmd) {
        if (cmd == null || cmd.requestId() == null
                || cmd.authenticatedCustomerId() <= 0
                || cmd.items() == null || cmd.items().isEmpty()
                || cmd.items().size() > 50) {
            throw new IllegalArgumentException("Invalid order");
        }

        List<ItemInput> sorted = new ArrayList<>(cmd.items());
        // Check for null before invoking Comparator on productId.
        for (ItemInput item : sorted) {
            if (item == null) {
                throw new IllegalArgumentException("Null order item");
            }
        }
        sorted.sort(Comparator.comparingLong(ItemInput::productId));

        long previous = Long.MIN_VALUE;
        for (ItemInput item : sorted) {
            if (item.productId() <= 0
                    || item.quantity() <= 0
                    || item.quantity() > 1000
                    || item.productId() == previous) {
                throw new IllegalArgumentException(
                        "Invalid or duplicate order item");
            }
            previous = item.productId();
        }
        return List.copyOf(sorted);
    }
}
```

**Implementation note:** the code above only validates and orders the command; rules on total quantities, per-customer quotas, product status, and purchase eligibility belong in the domain and must be **verified against authoritative source data** inside the transaction. For HTTP DTOs, separate principal identity from the request body so clients cannot spoof `authenticatedCustomerId`.

## 5. Executing Multiple Steps in One Spring JDBC Transaction

Assumes Java 17+, Spring Boot 3.x, `JdbcTemplate`, and a transaction manager bound to the same PostgreSQL `DataSource`.

We add a test-only seam (**never a client-facing feature**) to inject failures after each step.

```java
interface ReservationCheckpoint {
    void hit(String point);
}

@org.springframework.stereotype.Component
class NoopReservationCheckpoint implements ReservationCheckpoint {
    @Override
    public void hit(String point) {
        // Production: do nothing.
    }
}
```

Core service:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderReservationService {
    private final JdbcTemplate jdbc;
    private final ReservationCheckpoint checkpoint;

    public OrderReservationService(
            JdbcTemplate jdbc,
            ReservationCheckpoint checkpoint) {
        this.jdbc = jdbc;
        this.checkpoint = checkpoint;
    }

    @Transactional
    public ReservationReceipt reserve(ReserveCommand command) {
        List<ItemInput> items = ReserveValidation.normalized(command);

        // Step 1: insert order header, not yet committed.
        Long orderId = jdbc.queryForObject("""
            INSERT INTO customer_order
                (request_id, customer_id, status)
            VALUES (?, ?, 'RESERVED')
            RETURNING order_id
            """,
            Long.class,
            command.requestId(),
            command.authenticatedCustomerId());

        if (orderId == null) {
            throw new IllegalStateException("No order ID returned");
        }
        checkpoint.hit("AFTER_HEADER");

        BigDecimal total = new BigDecimal("0.00");

        // Steps 2-3: lock, deduct stock, and insert each line.
        // items are already sorted ascending by productId.
        for (ItemInput item : items) {
            StockRow stock = jdbc.queryForObject("""
                SELECT product_id, unit_price, available_qty, active
                FROM catalog_stock
                WHERE product_id = ?
                FOR UPDATE
                """,
                (rs, rowNumber) -> new StockRow(
                    rs.getLong("product_id"),
                    rs.getBigDecimal("unit_price"),
                    rs.getLong("available_qty"),
                    rs.getBoolean("active")),
                item.productId());

            // If product does not exist, queryForObject throws.
            // Missing record or inactive status => rollback.
            if (stock == null || !stock.active()) {
                throw new IllegalStateException("Product unavailable");
            }
            if (stock.availableQty() < item.quantity()) {
                throw new IllegalStateException("Insufficient stock");
            }

            int changed = jdbc.update("""
                UPDATE catalog_stock
                SET available_qty = available_qty - ?,
                    version = version + 1
                WHERE product_id = ?
                  AND active = TRUE
                  AND available_qty >= ?
                """,
                item.quantity(),
                item.productId(),
                item.quantity());

            if (changed != 1) {
                throw new IllegalStateException(
                    "Stock changed or unavailable");
            }
            checkpoint.hit("AFTER_STOCK:" + item.productId());

            BigDecimal lineTotal = stock.unitPrice()
                .multiply(BigDecimal.valueOf(item.quantity()));

            jdbc.update("""
                INSERT INTO order_line
                    (order_id, product_id, quantity, unit_price, line_total)
                VALUES (?, ?, ?, ?, ?)
                """,
                orderId,
                item.productId(),
                item.quantity(),
                stock.unitPrice(),
                lineTotal);

            checkpoint.hit("AFTER_LINE:" + item.productId());
            total = total.add(lineTotal);
        }

        // Step 4: finalize order total amount.
        int updatedOrder = jdbc.update("""
            UPDATE customer_order
            SET total_amount = ?
            WHERE order_id = ?
            """, total, orderId);

        if (updatedOrder != 1) {
            throw new IllegalStateException("Order disappeared");
        }
        checkpoint.hit("AFTER_TOTAL");

        // Step 5: record notification intent *in the same transaction*.
        jdbc.update("""
            INSERT INTO order_outbox
                (event_id, order_id, event_type)
            VALUES (?, ?, 'ORDER_RESERVED')
            """, UUID.randomUUID(), orderId);
        checkpoint.hit("AFTER_OUTBOX");

        // Returning from method body is not yet an independent guarantee:
        // Spring transaction interceptor commits when the method exits.
        return new ReservationReceipt(orderId, total);
    }
}
```

### 5.1. Why Is This a Single Transaction?

- `@Transactional` is applied by Spring when `reserve` is invoked **through the bean proxy** with a matching transaction manager.
- All `JdbcTemplate` operations use the **same `DataSource`/transaction manager**, so they participate in one thread-bound transaction. Never manually open `DriverManager.getConnection(...)` in autocommit mode inside helpers.
- Unchecked exceptions escaping the method normally cause Spring **to roll back by default** (unless rollback rules are customized). The test hook throws `RuntimeException` to exercise this behavior.
- `SELECT ... FOR UPDATE` locks each product row; locks are held until the transaction commits or rolls back.
- `UPDATE ... AND available_qty >= ?` guards against negative stock at write time, while `CHECK (available_qty >= 0)` acts as the DB safeguard.
- The outbox entry is **DB data**, not a message already dispatched to a broker. Therefore it rolls back cleanly along with the order.

**Never call** `this.reserve(...)` from another method in the same bean and expect proxy transactions to apply under standard Spring proxies. Nor should you invoke write methods on a new async thread expecting that thread to inherit the current transaction.

### 5.2. Why Lock Ordering Matters

Suppose two concurrent requests order two products in opposite order:

```text
Request A raw: [11, 22]
Request B raw: [22, 11]

After normalization:
Request A: [11, 22]
Request B: [11, 22]
```

Every write path in the service acquires `FOR UPDATE` on product 11 before product 22. That reduces the chance of `T1` holding 11 while waiting for 22 and `T2` holding 22 while waiting for 11. **It does not eliminate all deadlocks** when other tables or transactions acquire locks in different orders; you still need `40P01` handling and concurrency tests.

### 5.3. Why Not Compute Prices from the Request?

Clients can submit stale prices, alter amounts, or lack eligibility for discounts. `unit_price` is read from `catalog_stock` while holding the row lock, then saved to `order_line` as a **price snapshot at order time**. If product prices change later, past invoices must not mutate to reflect current catalog prices.

This is a domain decision in this example: the system locks prices at placement time. If an application supports time-limited quotes or promotional rules, store approved quotes in a durable source and verify validity inside the transaction.

## 6. When Commit Succeeds, What State Must the Database Have?

For the request in section 1, after commit:

| Table | Before | After Commit |
| --- | --- | --- |
| `catalog_stock`: product 11 | `available_qty=5` | `available_qty=3` |
| `catalog_stock`: product 22 | `available_qty=4` | `available_qty=3` |
| `customer_order` | No row for this request ID | One `RESERVED` row, `total_amount=55.00` |
| `order_line` | No lines for new order | Two lines: `(11, 2, 15.00, 30.00)` and `(22, 1, 25.00, 25.00)` |
| `order_outbox` | No event for order | One undelivered `ORDER_RESERVED` row |

Verification queries:

```sql
SELECT product_id, available_qty, version
FROM catalog_stock
WHERE product_id IN (11, 22)
ORDER BY product_id;

SELECT order_id, request_id, customer_id, status, total_amount
FROM customer_order
WHERE request_id = :requestId;

SELECT product_id, quantity, unit_price, line_total
FROM order_line
WHERE order_id = :orderId
ORDER BY product_id;

SELECT event_id, event_type, delivered_at
FROM order_outbox
WHERE order_id = :orderId;
```

Concluding “committed” must rely on **reading from an independent connection/transaction after the service proxy returns**, not reading inside the same transaction prior to commit. A transaction sees its own uncommitted writes, so asserting inside the same transaction can produce **false positives**.

### 6.1. Return Value and Persisted State Can Diverge on Network Errors

Even when the `@Transactional` method body builds a `ReservationReceipt`, Spring still has to execute commit in the interceptor. When commit succeeds and the response path stays intact, the API returns success. If the connection drops right at commit, PostgreSQL may have committed even though Java receives an exception. Section 10 addresses **unknown commit outcomes**.

## 7. When Any Step Fails: Roll Back Everything

Suppose product 11 has enough stock, while product 22 is out of stock. The service may have executed:

```text
BEGIN
INSERT customer_order
SELECT FOR UPDATE catalog_stock(11)
UPDATE catalog_stock(11): 5 -> 3
INSERT order_line(11)
SELECT FOR UPDATE catalog_stock(22)
Detect insufficient available_qty
THROW RuntimeException
ROLLBACK
```

After rollback, stock for product 11 must **return to 5** with no order header, lines, or outbox remaining for that request. You do not need to write a manual SQL statement “adding back 2 units” in a catch block when all operations share **the same transaction**: true rollback discards all uncommitted changes.

### 7.1. Fault-Injection Checkpoint Matrix

| Checkpoint / Condition | Which SQL Statements Have Run? | State After Rollback |
| --- | --- | --- |
| `AFTER_HEADER` | Order header inserted | No order header; stock untouched. |
| `AFTER_STOCK:11` | Header inserted and stock 11 deducted | Stock 11 returns to 5; no order/line/outbox. |
| `AFTER_LINE:11` | One order line inserted | No lines or header; stock untouched. |
| `AFTER_STOCK:22` | Stock deducted for both 11 and 22 | Both stocks revert to initial values; no order. |
| `AFTER_LINE:22` | Both lines inserted | Lines, header, and all stock deductions roll back. |
| `AFTER_TOTAL` | Total `55.00` computed and written | No header or order lines remain. |
| `AFTER_OUTBOX` | Event inserted, not yet committed | No outbox event, order, or stock changes remain. |
| Invalid FK, unique, or check | Database rejects write statement | Failed transaction must roll back; no partial state kept. |

**Important:** a test throwing an exception **before sending the first SQL statement** and asserting zero rows does not prove multi-step rollback. Placing fault points **after real SQL statements have executed**—such as `AFTER_STOCK:22` and `AFTER_OUTBOX`—provides meaningful evidence.

### 7.2. Why Not Catch Errors and Ignore Them?

```java
@Transactional
public void wrong() {
    jdbc.update("UPDATE catalog_stock SET ..."); // Illustrative.
    try {
        jdbc.update("INSERT INTO order_line ..."); // May fail.
    } catch (RuntimeException ignored) {
        // Wrong: returning 'success' expecting the transaction to stay valid.
    }
}
```

In Spring, unchecked exceptions normally must **escape through the transaction interceptor** to trigger rollback. In PostgreSQL, many SQL errors also put the transaction into an *aborted* state until rolled back (or rolled back to a proper savepoint).

If you need to translate technical errors into business responses, do so at a **boundary outside the rolled-back transaction**, or explicitly mark the transaction rollback-only and verify final state. Never return success from a method with partially executed writes.

## 8. Integration Testing: Real PostgreSQL Instead of Mocks Only

Mocking repositories tests validation and orchestration flow, but does not prove:

- SQL syntax and JDBC type mapping are actually valid.
- PostgreSQL enforces `CHECK`, `UNIQUE`, and `FOREIGN KEY` constraints.
- All operations share the same transaction for commit/rollback.
- `FOR UPDATE` actually locks rows under concurrency.
- Outbox rows also roll back when the service fails.

Use JUnit 5, Spring Boot Test, and Testcontainers PostgreSQL. The example assumes the `CREATE TABLE` schema from section 3 has been applied via migrations or test SQL initialization.

### 8.1. Test Configuration Skeleton with Fault Hook

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Testcontainers
@Import(OrderReservationIntegrationTest.TestFaultConfig.class)
class OrderReservationIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    static final class InjectedFault extends RuntimeException {
        InjectedFault(String point) {
            super("Injected failure at " + point);
        }
    }

    static final class TestCheckpoint implements ReservationCheckpoint {
        volatile String failAt;

        @Override
        public void hit(String point) {
            if (point.equals(failAt)) {
                throw new InjectedFault(point);
            }
        }
    }

    @TestConfiguration
    static class TestFaultConfig {
        @Bean
        @Primary
        TestCheckpoint testCheckpoint() {
            return new TestCheckpoint();
        }
    }

    @Autowired OrderReservationService service;
    @Autowired JdbcTemplate jdbc;
    @Autowired TestCheckpoint checkpoint;

    @BeforeEach
    void setUp() {
        checkpoint.failAt = null;
        jdbc.update("DELETE FROM order_outbox");
        jdbc.update("DELETE FROM order_line");
        jdbc.update("DELETE FROM customer_order");
        jdbc.update("DELETE FROM catalog_stock");
        jdbc.update("""
            INSERT INTO catalog_stock
                (product_id, sku, unit_price, available_qty, active)
            VALUES
                (11, 'P-011', 15.00, 5, TRUE),
                (22, 'P-022', 25.00, 4, TRUE)
            """);
    }

    private ReserveCommand validCommand(UUID requestId) {
        return new ReserveCommand(requestId, 501L, List.of(
            new ItemInput(11L, 2L),
            new ItemInput(22L, 1L)));
    }

    private long stock(long productId) {
        return jdbc.queryForObject("""
            SELECT available_qty FROM catalog_stock WHERE product_id = ?
            """, Long.class, productId);
    }

    private int countOrders(UUID requestId) {
        return jdbc.queryForObject("""
            SELECT COUNT(*) FROM customer_order WHERE request_id = ?
            """, Integer.class, requestId);
    }

    // Add the @Test methods from the following sections to this class.
}
```

To inspect outbox/order lines, resolve `order_id` from `request_id` and count child tables; `countOrders` queries only `customer_order` because not every table carries `request_id`. Use fixed SQL statements rather than concatenating table names dynamically from requests.

**Do not put `@Transactional` on the test class** when proving commits: Spring Test normally rolls back test transactions automatically at the end of a test, causing `@Transactional(REQUIRED)` services to join an outer transaction that never actually commits. Here each service call passes through the Spring proxy and subsequent `JdbcTemplate` verification queries run outside any test transaction.

### 8.2. Successful Commit Test

```java
@Test
void commitsOrderStockLinesAndOutbox() {
    UUID requestId = UUID.randomUUID();
    ReservationReceipt receipt = service.reserve(validCommand(requestId));

    assertEquals(new BigDecimal("55.00"), receipt.totalAmount());
    assertEquals(3L, stock(11L));
    assertEquals(3L, stock(22L));

    assertEquals(1, countOrders(requestId));
    Integer lineCount = jdbc.queryForObject("""
        SELECT COUNT(*) FROM order_line WHERE order_id = ?
        """, Integer.class, receipt.orderId());
    Integer outboxCount = jdbc.queryForObject("""
        SELECT COUNT(*) FROM order_outbox
        WHERE order_id = ? AND event_type = 'ORDER_RESERVED'
        """, Integer.class, receipt.orderId());
    assertEquals(2, lineCount);
    assertEquals(1, outboxCount);

    BigDecimal storedTotal = jdbc.queryForObject("""
        SELECT total_amount FROM customer_order WHERE order_id = ?
        """, BigDecimal.class, receipt.orderId());
    assertEquals(new BigDecimal("55.00"), storedTotal);
}
```

Once the service proxy returns and the database commits, independent verification queries see **all** changes. Never assert only `receipt.orderId() > 0`: an ID can be allocated even if the transaction later rolls back, and sequences/identities do not necessarily revert on rollback.

### 8.3. Rollback Test After Deducting Both Products

```java
@Test
void rollsBackAllStepsWhenFailureAfterSecondStockChange() {
    UUID requestId = UUID.randomUUID();
    checkpoint.failAt = "AFTER_STOCK:22";

    assertThrows(InjectedFault.class, () ->
        service.reserve(validCommand(requestId)));

    // Read outside the finished service transaction.
    assertEquals(5L, stock(11L));
    assertEquals(4L, stock(22L));
    assertEquals(0, countOrders(requestId));

    assertEquals(0, jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_line", Integer.class));
    assertEquals(0, jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_outbox", Integer.class));
}

@Test
void rollsBackOutboxAndOrderWhenFailureImmediatelyBeforeCommit() {
    UUID requestId = UUID.randomUUID();
    checkpoint.failAt = "AFTER_OUTBOX";

    assertThrows(InjectedFault.class, () ->
        service.reserve(validCommand(requestId)));

    assertEquals(5L, stock(11L));
    assertEquals(4L, stock(22L));
    assertEquals(0, countOrders(requestId));
    assertEquals(0, jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_line", Integer.class));
    assertEquals(0, jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_outbox", Integer.class));
}
```

`AFTER_OUTBOX` still executes **before the interceptor performs `COMMIT`**. Therefore this test verifies rollback after the final SQL statement, **not** the case where commit succeeded yet Java lost the `COMMIT` response. Keep those two tests separate.

### 8.4. Insufficient Stock Test on the Last Product

```java
@Test
void insufficientStockOnLastItemDoesNotPartiallyReserveFirstItem() {
    jdbc.update("""
        UPDATE catalog_stock SET available_qty = 0
        WHERE product_id = 22
        """);

    UUID requestId = UUID.randomUUID();
    assertThrows(IllegalStateException.class, () ->
        service.reserve(validCommand(requestId)));

    assertEquals(5L, stock(11L));
    assertEquals(0L, stock(22L));
    assertEquals(0, countOrders(requestId));
    assertEquals(0, jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_line", Integer.class));
    assertEquals(0, jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_outbox", Integer.class));
}
```

Also test nonexistent products, `active = FALSE`, prices violating DB constraints, duplicate `request_id` errors, and outbox `INSERT` failures. If a JDBC error puts the PostgreSQL transaction into an *aborted* state, let the transaction finish by rolling back before handling business logic in an outer transaction.

### 8.5. What Must Tests Verify to Avoid False Greens?

| Misconception | More Reliable Check |
| --- | --- |
| “The method threw no exception, so it committed.” | Read data after the Spring proxy finishes with no outer test transaction wrapping it. |
| “We got an order ID, so it definitely committed.” | Sequences can advance even when transactions roll back; query the row by `request_id`. |
| “`assertThrows` is enough to prove rollback.” | Inject failures after real SQL runs; confirm no order, lines, or outbox remain and stock reverted. |
| “The total is right, so lines are right.” | Verify lines, quantities, unit prices, totals, and FKs. |
| “Mock repository tests prove transactions.” | Real PostgreSQL with a transaction manager/connection is required. |
| “JPA `flush` means commit.” | `flush` sends SQL yet can still roll back; verify after commit. |

## 9. Two Concurrent Requests: Preventing Overselling

Suppose product 11 has only **1** unit left, and two requests with different `request_id`s both try to buy **1**. If Java reads stock and then writes an absolute value like:

```java
// COUNTER-EXAMPLE: reading quantity first then writing an absolute number,
// without appropriate locks or update predicates.
long current = repository.findAvailable(11L);
repository.setAvailable(11L, current - 1);
```

Both requests can read `1` and both believe they succeeded. The system can record **two orders** while deducting stock only once (lost update).

In the service from section 5:

1. Request A acquires `SELECT ... FOR UPDATE` on product 11.
2. Request B waits when attempting to lock the same row.
3. A checks stock, deducts `1 → 0`, and commits.
4. B acquires the lock, reads stock `0`, and rolls back due to insufficient inventory.

Without pre-locking, `UPDATE ... SET available_qty = available_qty - 1 WHERE available_qty >= 1` can also protect single-row invariants at write time when affected row counts are handled properly. Here we keep `FOR UPDATE` to read **price and stock** consistently inside one transaction before inserting order lines; locking carries concurrency costs that should be measured.

### 9.1. Concurrency Test

Using two independent workers, start them nearly simultaneously with a latch and verify state after both complete:

```java
import java.util.UUID;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

// In a separate test, after setUp and before running workers:
jdbc.update("""
    UPDATE catalog_stock SET available_qty = 1
    WHERE product_id = 11
    """);

ExecutorService workers = Executors.newFixedThreadPool(2);
CountDownLatch start = new CountDownLatch(1);

try {
    java.util.concurrent.Callable<Boolean> place = () -> {
        start.await();
        try {
            service.reserve(new ReserveCommand(
                UUID.randomUUID(), 501L,
                List.of(new ItemInput(11L, 1L))));
            return true;
        } catch (IllegalStateException insufficient) {
            return false;
        }
    };

    Future<Boolean> first = workers.submit(place);
    Future<Boolean> second = workers.submit(place);
    start.countDown();

    int successes =
        (first.get(10, TimeUnit.SECONDS) ? 1 : 0)
      + (second.get(10, TimeUnit.SECONDS) ? 1 : 0);

    assertEquals(1, successes);
    assertEquals(0L, stock(11L));
    assertEquals(1, jdbc.queryForObject(
        "SELECT COUNT(*) FROM customer_order", Integer.class));
    assertEquals(1, jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_outbox", Integer.class));
} finally {
    workers.shutdownNow();
}
```

This snippet belongs **inside a JUnit test method**, relying on the imports, JUnit assertions, and beans from section 8. A latch starts workers closely together without forcing an exact lock schedule. To reproduce a specific race, place barriers at checkpoints inside the transaction with finite timeouts. Each worker must use an independent connection/transaction—**never share a mutable JDBC `Connection` or JPA `EntityManager` across two threads**.

## 10. Idempotency and Unknown Commit Outcomes

### 10.1. What Does `UNIQUE(request_id)` Solve?

If a client retries with the same `request_id`, the database prevents creating **two committed orders** with the same key. However, `UNIQUE` only prevents duplicate data; to make an API genuinely *idempotent*, it must:

1. Look up the saved order by request ID on the **authoritative PostgreSQL primary**.
2. Compare the customer and normalized **list of product IDs/quantities** against the retry request.
3. If the payload matches, return the **stored result** without deducting stock again.
4. If the payload differs, report a request-key conflict; never silently reuse the existing order.
5. If no confirmed data exists or the DB cannot be read, return **UNKNOWN/pending reconciliation** and retry within bounds using the **same request ID**.

Lookup example:

```sql
SELECT order_id, customer_id, status, total_amount
FROM customer_order
WHERE request_id = :requestId;

SELECT product_id, quantity
FROM order_line
WHERE order_id = :orderId
ORDER BY product_id;
```

In this model, `customer_order` and `order_line` must be treated as an **immutable request history** after placement so payload verification stays stable. In systems supporting cancellations or returns, store a separate immutable request fingerprint/record rather than inferring from mutable order lines.

### 10.2. Why Never Retry with a New Request ID on Timeout?

Timeline:

```mermaid
sequenceDiagram
    participant C as HTTP client / Java service
    participant D as PostgreSQL
    C->>D: BEGIN, write order + stock + lines + outbox
    C->>D: COMMIT
    D->>D: Transaction commits successfully
    D--xC: COMMIT response lost
    Note over C: Network error does not prove rollback
    C->>D: New connection: SELECT by request_id K
    D-->>C: If K exists: return committed result
```

A timeout around `COMMIT` can happen after PostgreSQL records the commit yet **before Java receives the ACK**. Returning a definitive failure or generating another request ID to retry can produce unintended business consequences.

**Never use** a hook throwing `RuntimeException` at `AFTER_OUTBOX` to simulate this scenario: that hook runs **before** commit and proves rollback, not lost ACK after commit. Testing lost ACK properly requires a network proxy/fault injection coordinated at the JDBC/`COMMIT` boundary, or testing reconciliation logic for **both committed and uncommitted possibilities**.

### 10.3. Handling Duplicate Key Errors Outside the Failed Transaction

If a request repeats `request_id`, `INSERT customer_order` may raise `SQLSTATE 23505` (translated by Spring to `DuplicateKeyException` depending on driver/translator). The transaction that hit the unique error must roll back; logic looking up the prior result should run **after the failed transaction ends**, in a fresh transaction, rather than catching the error and continuing SQL inside an aborted PostgreSQL transaction.

Never automatically treat every `23505` as “duplicate request”: a system has multiple unique constraints. Inspect the constraint name/error source to distinguish request keys, business keys, and mapping bugs, while avoiding leaking sensitive details in responses.

### 10.4. `SQLSTATE`, Deadlocks, and Retries

| Condition | Correct Behavior |
| --- | --- |
| `23505` — duplicate request | Transaction fails/rolls back; look up by key, compare payload, return stored result or conflict. |
| `23503` — FK violation | Never create lines/orders with missing references; return appropriate error after rollback. |
| `23514` — CHECK violation | Prevent negative stock or invalid quantities; investigate bug/schema mismatch. |
| `40P01` — deadlock | DB aborts one transaction; retry the **entire transaction** if operation is idempotent and budget allows. |
| `40001` — serialization failure | Retry the entire transaction in a fresh transaction, not a single statement inside the failed transaction. |
| Connection error around `COMMIT` | Outcome uncertain; reconcile on authoritative DB by `request_id`. |

Retries must have attempt limits, backoff, and metrics; never spin in infinite retry loops when products are out of stock. Every retry must keep the same logical request ID and re-verify prices/stock from the database.

## 11. Outbox: Write in Transaction, Publish After Commit

In this lesson, `order_outbox` records the intent to emit `ORDER_RESERVED`. A worker processes it **after the row has committed**.

```mermaid
flowchart LR
    T["Order placement transaction"] -->|"Atomic commit"| DB[("Order + Lines + Stock + Outbox")]
    DB --> W["Outbox worker"]
    W --> M["Message broker / Email"]
    M --> R["Idempotent consumer"]
```

Why not send emails or broker messages inside the `@Transactional` method before commit?

- If the email sends and the DB rolls back, the customer receives a notification for a nonexistent order.
- If the DB commits and the process dies before sending, the notification is lost.
- Network calls inside a transaction hold connections and locks longer, increasing contention.

An outbox does not guarantee exactly-once delivery on its own. A worker may publish successfully and crash before setting `delivered_at`, causing redelivery on restart. Idempotent consumers/event IDs and retry/backoff remain essential.

For production workers, use claiming/leasing or an appropriate locking strategy, monitor backlogs, classify undeliverable errors, and maintain outbox rows per retention policies. Never hold long DB transactions open while waiting on a broker.

## 12. Transaction Boundaries and Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Each SQL statement runs in its own autocommit | Can deduct stock for one item and stop without rolling back the whole operation. | One service-level transaction; all repositories share the transaction manager. |
| Calling `this.reserve` inside the same bean | Proxy interceptor may not run; transaction may not apply as intended. | Call via bean/proxy or redesign service boundaries. |
| Catching unchecked exceptions inside service and returning success | Spring may not mark rollback; PostgreSQL may be aborted. | Let errors propagate, roll back, then handle outside; or manage rollback-only explicitly. |
| Writing outbox with a separate `REQUIRES_NEW` | Event can commit even if the main order rolls back. | Outbox must join the same business transaction. |
| Calling HTTP payment before commit | DB rollback cannot undo external payments. | Separate into post-commit/saga flows + idempotency and reconciliation. |
| Using client prices or caches as order authority | Prices/stock can be tampered with or stale. | Read authoritative DB with proper locks/update conditions. |
| Using `double` for money | Binary floating-point error can corrupt prices/totals. | `NUMERIC` in SQL and `BigDecimal` in Java. |
| Locking multiple products in request order | Raises deadlock risk between opposite-ordered items. | Canonicalize lock order; still handle possible deadlocks. |
| Relying on Java `if`-checks then writing absolute stock | Races/lost updates cause overselling. | Row locks or atomic conditional updates + DB constraints. |
| Testing with `@Transactional` on test class and default rollback | Easy to observe uncommitted rows and draw false conclusions. | Observe post-commit state from an independent transaction. |
| Retrying commit errors with a new request ID | Risks executing two business operations for one original request. | Preserve idempotency key and reconcile authoritative state. |

### 12.1. `@Transactional` and Checked Exceptions

By default, Spring traditionally rolls back on unchecked exceptions and `Error`; checked exceptions may require `rollbackFor` or explicit rollback configuration. If business logic throws a checked exception after running SQL, decide explicitly whether rollback is desired and **write a test for that policy**.

`REQUIRES_NEW` starts an independent transaction that can commit on its own; `NESTED` can use savepoints when supported by the transaction manager/resource. Never use them to “split up” an operation requiring end-to-end atomicity without understanding commit/rollback effects.

### 12.2. Isolation Does Not Replace Constraints

`@Transactional` does not automatically lock every predicate you read. `READ COMMITTED` plus `SELECT ... FOR UPDATE` protects locked rows and conditional quantity updates; `UNIQUE(request_id)` protects against duplicate requests. When adding a rule like “at most N orders per day,” design multi-row invariant protection rather than adding a bare `SELECT COUNT(*)` and assuming no concurrency race.

## 13. Performance, Security, and Operational Testing

When the multi-item order flow faces high load:

- **Keep transactions short:** validate requests before writing, avoid HTTP/broker calls inside transactions, and avoid unnecessary N+1 queries.
- **Bound line counts:** e.g., maximum 50 items per request so the number of locked rows per transaction stays predictable.
- **Monitor the connection pool:** Hikari active/pending/acquire/usage times; long-locking transactions tie up connections and cause pool queueing.
- **Monitor PostgreSQL:** `pg_stat_activity`, `pg_blocking_pids`, `wait_event_type`, deadlock rates, transaction age, lock waits, and SQL latency.
- **Track business errors:** insufficient stock is an expected conflict, distinct from DB outages, deadlocks, uniqueness errors, and unknown commits.
- **Protect data:** do not log full payloads containing PII or credentials; use controlled request/trace IDs, enforce length bounds, and validate customer/tenant authorization.
- **Backup and restore:** recovery must keep order/line/stock/outbox relationships consistent up to the recovery target; test restores in isolated environments.
- **Schema evolution:** when adding required columns to orders/lines, roll out via expand/backfill/validate/contract so old and new writers stay compatible.

Never increase connection pool size merely because requests are waiting: the root cause may be row-lock contention on a hot product. Adding connections just lets more transactions queue on the same lock without increasing throughput.

### 13.1. Suggested Metrics

| Metric | Purpose |
| --- | --- |
| `order_reserve_success_total`, `order_reserve_failure_total` by error type | Distinguish API business outcomes from technical failures. |
| `order_reserve_duration` p50/p95/p99 | Observe user experience and transaction latency. |
| `jdbc_connection_acquire`, `hikaricp_pending`, `hikaricp_usage` | Separate pool queueing from long-held connections. |
| `db_lock_wait`, `db_deadlock_count` | Detect contention on hot products. |
| `outbox_pending_age`, `outbox_retry_total` | Detect committed events waiting to be delivered. |
| `idempotency_reconciled_total`, `commit_unknown_total` | Track cases needing commit-outcome readback. |

Never put `request_id`, `customer_id`, email, or SQL/payload contents in metric labels due to high cardinality and data leakage; diagnostic details belong in access-controlled logs and traces.

## 14. Comprehensive Test Suite Before Passing the Practice

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Valid order with 11×2 and 22×1 | One order `55.00`, two lines, one outbox; stock 11=3, 22=3. |
| T02 | Failure after inserting order header | No order remains; stock and child tables untouched. |
| T03 | Failure after deducting stock 11 | Stock 11 reverts to 5; no order/line/outbox. |
| T04 | Failure after deducting stock 22 | Both stocks revert to 5 and 4; no order/line/outbox. |
| T05 | Failure after inserting outbox | Everything rolls back, including the outbox row. |
| T06 | Product 22 lacks stock | No partial order reserving only product 11. |
| T07 | Product inactive or nonexistent | Rollback; appropriate business error returned. |
| T08 | Two concurrent requests for last unit | At most one order succeeds, stock non-negative. |
| T09 | Two requests with same `request_id` | At most one order; retry returns prior result if payload matches. |
| T10 | Same request ID with different payload | Old order untouched; idempotency key conflict reported. |
| T11 | Independent failure on `INSERT order_line`/outbox | Transaction and constraints roll back cleanly. |
| T12 | Deadlock or serialization failure | DB aborts transaction; full transaction retried on fresh tx within budget. |
| T13 | Connection error around `COMMIT` | Never assume rollback; reconcile by `request_id` on primary. |
| T14 | Test accidentally wrapped in auto-rollback transaction | Detect false positive and fix test setup. |
| T15 | Backup restore on test DB | No half-transactions; order/lines/stock/outbox match recovery target. |

**Never run write tests, kill DBs, or run chaos tests in production** just to demonstrate these scenarios. Use Testcontainers/isolated environments, independent connections, and finite timeouts for concurrency tests.

## 15. Extended Practice

**Task A — Implement and Prove Rollback**

1. Create `catalog_stock`, `customer_order`, `order_line`, and `order_outbox` with all constraints from section 3.
2. Use Spring JDBC and a transaction manager to build the `reserve` service with validated inputs and ascending-sorted product IDs.
3. Write down the **five key SQL statements** and explain what each modifies or locks and which constraint protects it.
4. Inject failures at `AFTER_STOCK:11`, `AFTER_STOCK:22`, `AFTER_TOTAL`, and `AFTER_OUTBOX`; after each failure, inspect all four tables from a fresh connection.
5. Compare against an intentionally broken version where each SQL runs in autocommit mode. Explain the partial state observed and fix the transaction boundary.

**Task B — Concurrency, Idempotency, and Operations**

1. Run two requests competing for the last unit of product 11 using a barrier and timed futures; assert exactly one order succeeds.
2. Resend the same `request_id` after a successful commit. Look up order/lines, compare the payload, and return the stored result without deducting stock twice.
3. Simulate both possibilities of an unknown commit: transaction committed and transaction uncommitted. Write a reconcile/retry algorithm using the same request ID and handling DB unavailability.
4. Submit orders listing products in opposite orders; verify the service normalizes lock order. Measure lock waits and handle deadlocks if triggered.
5. Measure p95/p99, Hikari pending, transaction age, SQL query counts, and outbox backlog. Identify three ways to shorten transactions without weakening invariants.

**Self-Check Questions**

1. Why does `INSERT customer_order` returning an order ID not prove the transaction committed?
2. If product 11's stock was deducted and product 22 is out of stock, why is no separate “add back” `UPDATE` needed when the transaction rolls back properly?
3. How do `CHECK available_qty >= 0` and `UPDATE ... WHERE available_qty >= ?` complement each other?
4. Why must prices come from the authoritative source instead of the client? Why store `unit_price` on the order line?
5. If two transactions lock 11 and 22 in opposite order, what can happen?
6. Does placing `@Transactional` on a method called internally via `this` always take effect?
7. Why can `@Transactional` on a test class cause commit tests to produce false greens?
8. Which transaction must the outbox write join to guarantee no event exists for a rolled-back order?
9. When a worker publishes a message and crashes before recording delivery, how must the system prevent duplicate processing?
10. If an HTTP client times out right as the DB runs `COMMIT`, can you conclude the transaction failed?
11. What does a unique request ID provide, and what additional steps make the API truly idempotent?
12. When should an entire transaction be retried, and why must you not retry a single SQL statement inside an errored PostgreSQL transaction?
13. If a test only asserts the order row count, which invariants could be missed?
14. Why can a DB transaction not roll back an HTTP payment already executed at an external provider?
15. Which operational signals distinguish connection pool exhaustion from row-lock contention?

## Key Takeaways

**A multi-step write business operation must have a transaction boundary matching the invariants it protects.** In order placement, the order header, order lines, stock deduction, order total, and outbox entry must commit or roll back together. PostgreSQL enforces this via row locks, conditional updates, `UNIQUE`, `FOREIGN KEY`, and `CHECK`; Java coordinates them via Spring `@Transactional` and a unified `DataSource`.

Test against **real PostgreSQL**, inject faults **after SQL has executed**, and read data outside the transaction to prove commit and rollback. Under concurrent load, lock in deterministic order and prevent negative stock; when connections drop around commit, reconcile by durable request key rather than retrying blindly. External side effects require an outbox or proper distributed protocols, because a PostgreSQL transaction cannot undo outbound HTTP calls or broker messages.
