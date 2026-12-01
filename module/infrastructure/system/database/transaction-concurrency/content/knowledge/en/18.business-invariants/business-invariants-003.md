# Deducting Inventory with Conditional UPDATE to Prevent Overselling

When multiple customers order the same product concurrently, the application must ensure that the sold or reserved quantity never exceeds the available supply. An error-prone pattern is reading inventory first, checking it in the application layer, and then sending an `UPDATE`. Two concurrent requests can both read the same stale quantity and both conclude that their order is valid.

A simpler and safer approach for a single inventory row is to place the check directly inside the `UPDATE` statement: only deduct the quantity if current inventory is still sufficient. Both checking and updating are executed by the database as a single atomic write operation on the same row.

## 1. Why Can Reading First and Deducting Afterward Cause Overselling?

Suppose product P has 10 units available. Two customers each order 7 units.

An application flow is often written like this:

1. SELECT inventory quantity.
2. Compare the read quantity with the quantity the customer wants to buy.
3. If sufficient, compute the new quantity in the application.
4. UPDATE inventory with the newly computed value.
5. Create the order.

If T1 and T2 both read before either transaction finishes writing, both see 10. Each transaction concludes that 7 units can be sold.

| Time | T1 | T2 | Committed Inventory |
|---|---|---|---:|
| 1 | Read inventory = 10 | | 10 |
| 2 | | Read inventory = 10 | 10 |
| 3 | Compute 10 - 7 = 3 | | 10 |
| 4 | | Compute 10 - 7 = 3 | 10 |
| 5 | Write value 3 and commit | | 3 |
| 6 | | Write value 3 and commit | 3 |

The example above can cause a lost update: both orders are accepted while inventory decreases only once. If the implementation uses a relative subtraction yet still relies on the stale read for validation, the result can even turn the quantity negative. The common root cause is that the check step and the update step are not coordinated atomically.

Never treat a successful SELECT as reserving the read stock. Data can change immediately after the SELECT statement finishes.

## 2. Placing the Condition Inside the Same UPDATE Statement

Suppose the inventory table stores available quantity:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available_qty BIGINT NOT NULL,
    CONSTRAINT ck_inventory_nonnegative
        CHECK (available_qty >= 0)
);
~~~

Conditional inventory deduction statement:

~~~sql
UPDATE inventory
SET available_qty = available_qty - :requested_qty
WHERE product_id = :product_id
  AND :requested_qty > 0
  AND available_qty >= :requested_qty;
~~~

Meaning of each condition:

- product_id = :product_id: updates only the targeted product. The primary key guarantees at most one row matches.
- :requested_qty > 0: disallows zero or negative order quantities. The application should still validate input before sending SQL.
- available_qty >= :requested_qty: deducts only if the current amount is sufficient.
- available_qty = available_qty - :requested_qty: the subtraction runs on the row's value at the moment the DBMS processes the write operation.

If 10 units exist and two transactions both request to deduct 7, one transaction updates the row first. After it commits, the other transaction must evaluate against the updated row state or receive a conflict error depending on isolation level. The condition `available_qty >= 7` is no longer true, so the second update does not succeed.

Expected outcome:

| Transaction | Requested Qty | UPDATE Result | Inventory After Operation |
|---|---:|---|---:|
| T1 | 7 | Updated 1 row | 3 |
| T2 | 7 | Updated 0 rows or conflict error to handle | 3 |

At no point are both orders accepted to sell a combined 14 units from a warehouse with only 10 units.

This is a *conditional update*. Checking the condition and subtracting reside in the same statement, so the application does not open a gap between SELECT and UPDATE where another request can slip in based on the same stale quantity.

## 3. Interpreting the Updated Row Count

After running the UPDATE statement, the application must check the affected row count.

| Updated Rows | Interpretation |
|---:|---|
| 1 | Product exists, requested quantity is valid, and stock is sufficient; deduction succeeded |
| 0 | No row matched all conditions: product does not exist, insufficient stock, or invalid status condition |
| Greater than 1 | Product key design or query filter has an issue; with product_id as primary key, this should never happen |

A 0-row result is usually a normal business outcome: not enough stock could be reserved for the current request. The application can return an out-of-stock or insufficient-quantity message.

If you need to distinguish a non-existent product from an existing product with insufficient stock, the application can read the state after the UPDATE fails. This extra read is only for messaging or diagnostics; never use that result to go back and decide to deduct stock non-atomically.

In some DBMSs, you can use RETURNING or OUTPUT to retrieve the updated row:

~~~sql
-- PostgreSQL
UPDATE inventory
SET available_qty = available_qty - 3
WHERE product_id = 42
  AND available_qty >= 3
RETURNING product_id, available_qty;
~~~

~~~sql
-- SQL Server
UPDATE dbo.Inventory
SET AvailableQty = AvailableQty - 3
OUTPUT inserted.ProductId, inserted.AvailableQty
WHERE ProductId = 42
  AND AvailableQty >= 3;
~~~

Syntax for returning post-UPDATE data differs by DBMS. With JDBC, executeUpdate() usually returns the number of updated rows; if you need the post-update value, use an API/syntax supported by your driver and database.

## 4. Java JDBC Example

With JDBC, the question mark `?` is a parameter placeholder. We can use a single statement to check and deduct stock:

~~~java
private static final String DECREMENT_STOCK = """
    UPDATE inventory
    SET available_qty = available_qty - ?
    WHERE product_id = ?
      AND ? > 0
      AND available_qty >= ?
    """;

static boolean reserveStock(
        Connection connection,
        long productId,
        long requestedQty) throws SQLException {

    if (requestedQty <= 0) {
        throw new IllegalArgumentException(
            "Order quantity must be greater than 0"
        );
    }

    try (PreparedStatement statement =
             connection.prepareStatement(DECREMENT_STOCK)) {

        statement.setLong(1, requestedQty);
        statement.setLong(2, productId);
        statement.setLong(3, requestedQty);
        statement.setLong(4, requestedQty);

        int updatedRows = statement.executeUpdate();

        if (updatedRows == 1) {
            return true;
        }

        if (updatedRows == 0) {
            return false;
        }

        throw new SQLException(
            "Unexpected number of inventory rows updated: "
                + updatedRows
        );
    }
}
~~~

This method returns true when the requested quantity is reserved, and false when the condition is not met. It does not commit on its own because transaction control belongs to the calling business flow.

Using PreparedStatement passes typed parameters safely and avoids concatenating input directly into SQL strings. Checking requestedQty > 0 in Java gives a clear input error; the condition in SQL acts as an extra safeguard if another call path skips validation.

When using bounded numeric types, choose a type large enough for quantities and enforce business limits. Prevent arithmetic overflow or unexpected type conversions.

## 5. Placing Stock Deduction and Order Creation in the Same Transaction

Succeeding in stock deduction while failing order creation leaves stock held without a corresponding order if the two operations are not in the same transaction.

A simple order creation flow:

~~~sql
BEGIN;

UPDATE inventory
SET available_qty = available_qty - 2
WHERE product_id = 42
  AND available_qty >= 2;

-- Application verifies that UPDATE affected exactly 1 row.
-- Otherwise, ROLLBACK and return insufficient stock.

INSERT INTO orders (order_id, customer_id, status)
VALUES (9001, 77, 'PENDING');

INSERT INTO order_item (order_id, product_id, quantity)
VALUES (9001, 42, 2);

COMMIT;
~~~

The steps must execute within the same transaction:

1. Validate input and determine the product/quantity to reserve.
2. Run the conditional UPDATE to deduct or reserve stock.
3. If the updated row count is not 1, roll back the entire transaction.
4. Create the order and order line items.
5. Commit when all operations succeed.

If inserting the order or a line item fails, rollback undoes the inventory deduction as well. If the transaction commits, both the order and the inventory count are persisted together.

In JDBC code, the transaction boundary can be implemented as follows:

~~~java
static long createOrder(
        DataSource dataSource,
        long customerId,
        long productId,
        long quantity) throws SQLException {

    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be greater than 0"
        );
    }

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            if (!reserveStock(connection, productId, quantity)) {
                throw new InsufficientStockException(productId);
            }

            long orderId = insertOrder(connection, customerId);
            insertOrderItem(connection, orderId, productId, quantity);

            connection.commit();
            return orderId;
        } catch (SQLException | RuntimeException error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
            throw error;
        }
    }
}
~~~

The insertOrder and insertOrderItem methods are application-specific implementations matching the schema. The key point is that they share the same connection and transaction as reserveStock.

In this example, InsufficientStockException is an application-specific business exception. In real implementations, ensure rollback is called for both business exceptions and SQL errors. If the exception is thrown after rollback completes, the caller layer can translate it into an “insufficient stock” response.

## 6. Do Not Use Inventory SELECT as the Final Decision

The application can still SELECT inventory to display estimated availability to the user, but that result is only informational as of the read time.

Example:

~~~sql
SELECT available_qty
FROM inventory
WHERE product_id = 42;
~~~

The returned number may change before the customer clicks the order button. When the user submits the request, the conditional UPDATE is what decides whether stock can actually be reserved.

A UI might display “5 items left” and let the user request 3 items, yet if another customer reserved 4 items right before, the conditional UPDATE will refuse to deduct 3 more.

This does not mean eliminating all stock-reading queries. It means never relying on a stale read to write an absolute value or allow a sale without re-checking atomically at the write step.

## 7. Differences When Multiple DBMSs Handle Concurrent UPDATEs

Database engines may use locking or MVCC differently, yet conditional UPDATE remains an appropriate pattern to protect a single-row invariant.

| DBMS | Relevant Behavior |
|---|---|
| PostgreSQL | UPDATE acquires a write lock on the row. Under READ COMMITTED, if it must wait for a competing UPDATE, the engine re-evaluates the condition against the latest row version; if the condition no longer holds, the row is not updated. Under REPEATABLE READ or SERIALIZABLE, a conflict can cause the transaction to fail with a serialization error. |
| MySQL InnoDB | UPDATE is a write operation and acquires locks on matching records. Competing transactions on the same row are serialized; the condition and subtraction execute within the statement. Lock scope also depends on indexes and isolation level. |
| SQL Server | UPDATE acquires the locks needed for the write operation. Under locking READ COMMITTED, competing write requests on the same row are serialized. Even when row versioning is enabled for reads, UPDATE still protects the written data. |

Do not assume every engine returns the exact same error type across all concurrent schedules. At higher isolation levels, a transaction may be aborted due to a serialization conflict instead of simply returning 0 updated rows. The application must handle both business outcomes and concurrency errors according to the driver and database in use.

The core of this pattern is that the check `available_qty >= requested_qty` lives in the same statement as the subtraction. If a transaction is aborted by a deadlock or serialization failure, roll back and retry the entire transaction in a new transaction; never reuse a decision from an earlier read.

## 8. The CHECK Constraint as an Additional Safeguard

The inventory table should have a constraint forbidding negative quantities:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_nonnegative
CHECK (available_qty >= 0);
~~~

This constraint protects the data directly in the database, even if another write path forgets the condition in its UPDATE statement.

However, CHECK does not replace conditional UPDATE:

- CHECK (available_qty >= 0) prevents negative values from being stored.
- WHERE available_qty >= requested_qty determines whether the current request can be accepted.
- SET available_qty = available_qty - requested_qty performs the atomic mutation.

If an UPDATE omits the condition, the constraint can cause the statement to fail when subtraction would produce a negative number. That protects data integrity, though the application would need to treat the constraint error as an insufficient-stock outcome. Conditional UPDATE generally enables cleaner handling via the affected row count.

Combine both to have statement-level validation and schema-level protection. Also use NOT NULL to avoid NULL values turning comparison predicates into UNKNOWN and making business logic unpredictable.

## 9. Multiple Products in a Single Order

An order can contain multiple SKUs. In that case, the transaction must reserve enough stock for every line item or roll back the entire order if any line lacks stock.

Suppose an order contains:

| Product | Required Qty |
|---|---:|
| P10 | 2 |
| P20 | 1 |
| P30 | 4 |

The transaction can execute conditional UPDATEs for each product before creating the order. If P10 and P20 succeed but P30 lacks stock, it must roll back to restore P10 and P20.

Pseudo-code:

~~~java
connection.setAutoCommit(false);

try {
    for (OrderLine line : lines) {
        boolean reserved = reserveStock(
            connection,
            line.productId(),
            line.quantity()
        );

        if (!reserved) {
            throw new InsufficientStockException(
                line.productId()
            );
        }
    }

    long orderId = insertOrder(connection, customerId);
    insertOrderLines(connection, orderId, lines);

    connection.commit();
} catch (Exception error) {
    connection.rollback();
    throw error;
}
~~~

Do not commit after each line item if business rules require the order to be accepted as a whole. An order should only reach a successful state once every line has sufficient reserved stock and the order data has been persisted.

### 9.1. Aggregating Duplicate SKU Lines

A shopping cart may contain the same product across multiple lines due to variants, promotions, or data representation. Before deducting stock, aggregate quantities by the actual inventory key, such as `product_id` or the `(warehouse_id, product_id)` pair.

For example, two lines for P10 with quantities 2 and 3 must be checked as a single request of 5 units. Checking each line separately can cause the application to overlook cross-line totals or perform unnecessary repeated updates.

Aggregation should use sufficiently large numeric types and check that the total stays within business limits. When saving `order_item`, original lines can be preserved if promotion details must be shown; however, inventory must be deducted by the corresponding aggregated demand.

### 9.2. Updating in a Stable Order to Reduce Deadlocks

Two orders may contain the same SKUs in different sequences:

- T1 deducts P10 then P20.
- T2 deducts P20 then P10.

T1 can hold the lock on P10 and wait for P20, while T2 holds P20 and waits for P10. This is a lock-ordering deadlock.

To reduce this risk, sort products in a consistent order—such as ascending `product_id`—before running the UPDATEs. If inventory is partitioned by warehouse, the order can be `(warehouse_id, product_id)`.

This rule must be applied across all related update flows. It reduces deadlocks caused by reversed ordering, though it does not eliminate every other deadlock in the system. If the database still aborts a transaction, the application must handle the error and retry the full transaction.

## 10. Available, On-Hand, and Reserved Inventory

Not every system deducts physical stock immediately when a customer places an order. Clearly define what each column represents.

A simple model:

- on_hand_qty: physical quantity in the warehouse.
- reserved_qty: quantity reserved for incomplete orders.
- available_qty: quantity still available to sell, usually equal to `on_hand_qty - reserved_qty`.

You can store `available_qty` directly for fast updates, or derive it from the two columns. If all three values are stored, ensure the relationship between them stays consistent within the same transaction.

A reservation-based design can increment `reserved_qty` if unreserved stock is sufficient:

~~~sql
UPDATE inventory
SET reserved_qty = reserved_qty + :requested_qty
WHERE product_id = :product_id
  AND on_hand_qty - reserved_qty >= :requested_qty
  AND :requested_qty > 0;
~~~

Here `on_hand_qty` is not reduced immediately. When the order ships from the warehouse, the system decrements both physical quantity and reserved quantity in an appropriate transaction.

When an order is cancelled or a reservation expires, release the reserved amount exactly once. If a background worker and a user action both process order cancellation, enforce an order status condition or idempotency so `reserved_qty` is not decremented twice.

If using a standalone `available_qty`:

~~~sql
UPDATE inventory
SET available_qty = available_qty - :requested_qty
WHERE product_id = :product_id
  AND available_qty >= :requested_qty
  AND :requested_qty > 0;
~~~

Clearly define the point of deduction: at order creation, at payment, or at reservation confirmation. This rule dictates when stock must be restored and how expired orders are handled.

## 11. Handling Duplicate Requests and Safe Retries

An HTTP request can be resent due to network timeouts, repeated button clicks, or the client failing to receive a response. If the application deducts stock on every received request, a single order can deduct inventory multiple times.

Use a unique request identifier (*idempotency key*) or an order ID with a unique constraint. Recording the request and deducting stock must reside in the same transaction.

General pattern:

1. Receive the idempotency key from the client.
2. Insert or look up the request record guarded by a unique constraint.
3. If the request has already completed, return the previous result.
4. If it is a new request, deduct stock with a conditional UPDATE.
5. Create the order and save the result linked to the idempotency key.
6. Commit.

If the transaction hits a deadlock or serialization failure, roll back and re-run the entire transaction. A unique constraint on the idempotency key prevents creating two orders for the same request when the client retries.

Do not store idempotency keys only in the memory of a single application instance, because a retried request may hit a different instance. Deduplication state must be persisted durably where all instances check the same store.

## 12. Distinguishing Out-of-Stock from Concurrency Errors

An UPDATE returning 0 rows and a transaction error are two distinct situations:

| Result | Meaning | How to Handle |
|---|---|---|
| UPDATE affects 1 row | Reserved/deducted sufficient quantity | Continue creating the order in the transaction |
| UPDATE affects 0 rows | Business condition not satisfied | Roll back any prior changes; return insufficient stock or product not found |
| Deadlock | Transaction chosen as victim | Roll back and retry the entire transaction with a cap |
| Serialization failure | Execution schedule did not satisfy isolation level | New transaction, re-read, and re-run the full business logic |
| Lock timeout | Lock wait exceeded threshold | Investigate wait times; retry only per policy |
| Constraint error | A data constraint was violated | Classify root cause; do not retry blindly |

If UPDATE returns 0 rows because of insufficient stock, retrying immediately usually will not help unless inventory is replenished or another transaction returns stock. This is a business outcome, not a technical fault.

If a transaction is aborted by a deadlock, retrying may succeed because the competing transaction has finished. However, the retry must re-execute the inventory check as well.

## 13. Optimizing When a Product Has Very High Order Volume

A popular product can become a hot row. Many transactions updating the same inventory row concurrently will wait on one another because the DBMS must serialize writes.

The conditional UPDATE pattern protects data correctness, yet it does not remove the serialization bottleneck on a single row. If throughput is too high, architectural changes may be needed:

- Partition inventory by warehouse, region, or batch if business rules permit.
- Use inventory buckets with separate locks and rebalance valid quantities among them.
- Reserve stock in batches or lots to reduce write frequency.
- Use a queue for ultra-hot products when order requests need to be serialized.
- Shorten transaction duration and avoid calling external services while holding locks.
- Monitor lock wait time, zero-row UPDATE rate, deadlock rate, and retry counts.

Do not split an inventory pool into multiple buckets just to boost throughput if aggregating and transferring stock across buckets lacks rules protecting the global total. The global invariant “total reserved items never exceed physical stock” must still hold.

## 14. Concurrency Testing to Prove No Overselling

A useful test must run multiple genuinely concurrent transactions against a test database.

Example:

- Create product P42 with available_qty = 10.
- Launch two concurrent workers.
- Each worker attempts to reserve 7 units using the same conditional UPDATE.
- Use a barrier so both workers start at nearly the same instant.
- Record updated row counts and transaction outcomes.
- Read inventory after both finish.

Expected results:

| Metric | Valid Outcome |
|---|---|
| Accepted requests | 1 |
| Total reserved quantity | 7 |
| Remaining inventory | 3 |
| Negative inventory | Never |
| Successfully created orders | 1 |

If the test uses SELECT followed by UPDATE with precomputed values, it can reproduce lost updates or overselling depending on how the write is structured. With conditional UPDATE, one request must fail or be reprocessed after reading the new state.

Also test scenarios where an order has multiple SKUs, a later line lacks stock after earlier lines updated, a client resends the same idempotency key, and transactions encounter deadlocks.

Do not check only the final state. Also confirm that failed orders leave no partially deducted stock behind and that retries do not create duplicate order records.

## 15. Implementation Checklist for Inventory Deduction

- [ ] Is the requested quantity validated as positive and within data type bounds?
- [ ] Does the UPDATE both check sufficient quantity and deduct in the same statement?
- [ ] Does the WHERE clause identify exactly one row via a unique key?
- [ ] Does the inventory column have NOT NULL and a non-negative CHECK constraint?
- [ ] Does the application inspect the updated row count?
- [ ] Are inventory deduction and order/order-item creation inside the same transaction?
- [ ] If one SKU has insufficient stock, are all prior changes for that order rolled back?
- [ ] Are multiple SKUs processed in a stable lock order?
- [ ] Are duplicate SKU lines aggregated before checking total quantity?
- [ ] Are rules for reservation, fulfillment, cancellation, and returns clearly defined?
- [ ] Do retried requests use a durably persisted idempotency key?
- [ ] Are deadlocks and serialization failures retried across the full transaction in a new transaction?
- [ ] Do tests run concurrent transactions and verify inventory never goes negative?

Deducting inventory with a conditional UPDATE is a direct way to protect a single-row invariant: decrement quantity only when the current value still meets the request. Placing the check inside the write statement eliminates the window between reading and updating. Combined with a non-negative constraint, a transaction encompassing order creation, stable lock ordering across multiple SKUs, and idempotency for retried requests, the system prevents overselling even when many customers order at the same time.
