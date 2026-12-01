# Conditional Updates by Version to Prevent Overwrites

## 1. The Problem: Two Users Editing the Same Row Concurrently

In multi-user applications, the following scenario is very common:

1. Employees A and B both open the same product's edit screen.
2. Both see data from **the same earlier point in time**.
3. A saves changes first.
4. B saves from the form opened earlier.
5. If the system does not check whether the data changed in between, B's save **overwrites A's change**.

This phenomenon is called a **lost update** — an update lost because a later write was based on stale state.

Initial example:

| product_id | unit_price | stock_qty | version_no |
| ---: | ---: | ---: | ---: |
| 101 | 100.00 | 10 | 1 |

A and B both read that row. A wants to sell two units, while B wants to change the price:

~~~text
T0  Database: price=100, qty=10, version=1
         |
         +------ A reads (100,10,1)
         |
         +------ B reads (100,10,1)
         |
T1  A saves full form: (price=100, qty=8)
         Database: price=100, qty=8
         |
T2  B saves stale full form: (price=120, qty=10)
         Database: price=120, qty=10
                                  ^^^^
                        A's stock change is lost!
~~~

What makes this dangerous is that **both UPDATE statements succeed without error**. If the SQL says only `WHERE product_id = 101`, the database has no idea B is submitting a stale form.

The solution in this lesson is **version-conditioned updates**, also known as *optimistic concurrency control*, *optimistic locking*, or row-level **compare-and-swap (CAS)**.

Core idea:

> Each row carries a `version_no`. The application reads both the data and the version. When writing, SQL modifies the row only if the current version still equals the read version, and **increments the version inside the exact same UPDATE**.

Core pattern:

~~~sql
UPDATE inventory_products
SET
    unit_price = :new_price,
    stock_qty = :new_qty,
    version_no = version_no + 1
WHERE product_id = :product_id
  AND version_no = :expected_version;
~~~

If someone else modified the row and bumped the version, `version_no = :expected_version` no longer matches. Consequently, **no row is overwritten**.

This lesson belongs to the **SQL Transactions** chapter, focusing on:

- Lost update mechanics and transaction contention;
- Designing a version column;
- `UPDATE ... WHERE id = ? AND version = ?` syntax;
- Interpreting affected row counts and classifying errors;
- Relationship to transactions, isolation levels, locks, and retries;
- Updating multiple columns, inventory, and money;
- PostgreSQL, MySQL, SQL Server, SQLite, and Oracle variants;
- Java/JDBC, JPA, and HTTP API integration;
- Edge cases, exercises, and practical rules.

## 2. Sample Dataset Used in This Lesson

DDL and primary SQL examples use **PostgreSQL**. The comparison section later covers corresponding syntax in other DBMSs.

### 2.1. Creating a Table with a Version Column

~~~sql
CREATE TABLE inventory_products (
    product_id     BIGINT PRIMARY KEY,
    sku            VARCHAR(30) NOT NULL UNIQUE,
    product_name   VARCHAR(120) NOT NULL,
    unit_price     NUMERIC(12, 2) NOT NULL,
    stock_qty      INTEGER NOT NULL,
    product_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    version_no     BIGINT NOT NULL DEFAULT 1,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_product_price
        CHECK (unit_price >= 0),
    CONSTRAINT chk_product_stock
        CHECK (stock_qty >= 0),
    CONSTRAINT chk_product_status
        CHECK (product_status IN ('ACTIVE', 'ARCHIVED')),
    CONSTRAINT chk_product_version
        CHECK (version_no >= 1)
);
~~~

### 2.2. Inserting Initial Data

~~~sql
INSERT INTO inventory_products (
    product_id, sku, product_name,
    unit_price, stock_qty, product_status,
    version_no
)
VALUES
    (101, 'BK-001', 'Notebook',      100.00, 10, 'ACTIVE', 1),
    (102, 'PN-002', 'Ballpoint pen',  20.00,  5, 'ACTIVE', 4),
    (103, 'KB-003', 'Keyboard',      500.00,  2, 'ACTIVE', 8);
~~~

| ID | SKU | Price | Stock | Status | Version |
| ---: | --- | ---: | ---: | --- | ---: |
| 101 | BK-001 | 100.00 | 10 | ACTIVE | 1 |
| 102 | PN-002 | 20.00 | 5 | ACTIVE | 4 |
| 103 | KB-003 | 500.00 | 2 | ACTIVE | 8 |

Role of each column:

- `product_id` is the **stable identity key** locating the row.
- `version_no` is the **concurrency state token**, not the primary key; it increments whenever a change counts as a new version.
- `unit_price`, `stock_qty`, `product_status` are business data.
- `updated_at` records display/audit timestamps; **not used as the version token in the main examples**.
- `CHECK` and `NOT NULL` continue enforcing data integrity alongside CAS.

### 2.3. Reading Row Data and Version Together

~~~sql
SELECT
    product_id,
    sku,
    product_name,
    unit_price,
    stock_qty,
    product_status,
    version_no
FROM inventory_products
WHERE product_id = 101;
~~~

Suppose the result is:

~~~text
product_id = 101
unit_price = 100.00
stock_qty  = 10
version_no = 1
~~~

The client must **keep `version_no = 1`** alongside the displayed data. When the user submits the form, `1` becomes the write request's `expected_version`.

Never discard `version_no` on read, query the **latest version** right at save time, and use that fresh version to write stale form fields. Doing so completely defeats change detection.

## 3. How Version-Conditioned UPDATE Works

### 3.1. Dual Condition: Right Row and Right Version

Suppose A updates stock from 10 to 8:

~~~sql
UPDATE inventory_products
SET
    unit_price = 100.00,
    stock_qty = 8,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 101
  AND version_no = 1
RETURNING
    product_id, unit_price, stock_qty, version_no;
~~~

On the initial data, PostgreSQL returns:

| product_id | unit_price | stock_qty | version_no |
| ---: | ---: | ---: | ---: |
| 101 | 100.00 | 8 | 2 |

The statement performs **three tasks simultaneously**:

1. Targets the exact row via `product_id = 101`.
2. **Writes only if no other update** changed the version away from `1`.
3. If the write succeeds, increments `version_no` to `2` inside **the same atomic UPDATE**.

This is not two separate steps ("check version then update"). The check is embedded directly inside the write command's predicate.

### 3.2. A Write Using a Stale Version Must Conditionally Match Zero Rows

B also read original version 1 and tries to save price 120 and stock 10:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    stock_qty = 10,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 101
  AND version_no = 1
RETURNING
    product_id, unit_price, stock_qty, version_no;
~~~

After A committed and the row moved to version 2, B's command **matches zero rows on key + version**:

~~~text
UPDATE affected rows = 0
RETURNING: no rows
Final data remains: price=100, qty=8, version=2
~~~

B must not silently treat this as "saved successfully." The application should report that the record changed, load current data, and let the user decide whether to keep, edit, or merge.

### 3.3. Failing to Bump Version Leaves Later Writes Unprotected

Broken example:

~~~sql
-- Bad design: checks version without changing version.
UPDATE inventory_products
SET stock_qty = 8
WHERE product_id = 101
  AND version_no = 1;
~~~

Without a trigger or other mechanism bumping version, the row stays at version 1. Another client still holding version 1 can overwrite it. `WHERE version_no = 1` **remains effective over time only if every meaningful update changes the token**.

Proper pattern using an integer version:

~~~sql
UPDATE inventory_products
SET
    stock_qty = 8,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1;
~~~

### 3.4. Do Not Split Check and Write into Two Unprotected Steps

Unsafe pattern:

~~~sql
-- Step 1: check version.
SELECT version_no
FROM inventory_products
WHERE product_id = 101;

-- Step 2: update without the version predicate.
UPDATE inventory_products
SET stock_qty = 8
WHERE product_id = 101;
~~~

Between SELECT and UPDATE, another transaction can modify the row. Having "checked the version" **is not enough** if the final UPDATE omits it from `WHERE` or lacks equivalent locking protection.

`UPDATE ... WHERE id = ? AND version_no = ?` is where **checking and writing are atomically combined per DBMS transaction mechanics**.

## 4. Two Sessions Updating Concurrently: Step-by-Step Timeline

Use two separate PostgreSQL connections, A and B. For clean illustration, assume row 101 was restored to `(price=100, qty=10, version=1)`.

### 4.1. Both Read the Same Version

Session A:

~~~sql
BEGIN;

SELECT unit_price, stock_qty, version_no
FROM inventory_products
WHERE product_id = 101;
-- 100.00, 10, 1
~~~

Session B:

~~~sql
BEGIN;

SELECT unit_price, stock_qty, version_no
FROM inventory_products
WHERE product_id = 101;
-- 100.00, 10, 1
~~~

Assume PostgreSQL `READ COMMITTED` isolation for this scenario.

### 4.2. Session A Updates and Commits

Session A:

~~~sql
UPDATE inventory_products
SET
    stock_qty = 8,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1
RETURNING stock_qty, version_no;
-- 8, 2

COMMIT;
~~~

Session B still holds the earlier read value: `expected_version=1`.

### 4.3. Session B Tries to Save Stale Data

Session B:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    stock_qty = 10,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1
RETURNING product_id, unit_price, stock_qty, version_no;
-- 0 rows, once A committed as described.

ROLLBACK;
~~~

Opening a fresh read afterward:

~~~sql
SELECT unit_price, stock_qty, version_no
FROM inventory_products
WHERE product_id = 101;
-- 100.00, 8, 2
~~~

B cannot accidentally revert stock from 8 back to 10.

### 4.4. What If Both UPDATEs Execute Truly Simultaneously?

When two sessions attempt to update the same row at once, the DBMS uses locking and concurrency control to serialize/resolve the writes. Under PostgreSQL `READ COMMITTED`, the second session **waits for the lock**, then re-evaluates the predicate against the updated committed row version once the first transaction ends.

If transaction A commits version 2, B's `version_no = 1` predicate fails, typically yielding 0 rows. At other isolation levels (such as PostgreSQL `REPEATABLE READ` or `SERIALIZABLE`), the session may receive a **serialization error** instead of 0 rows, depending on timing.

Therefore, clients must handle **both classes of signals**:

- **0 rows updated**: CAS predicate no longer matched, or row does not exist.
- **Transaction/concurrency error**: may require rollback and retry per DBMS rules.

Never assume `UPDATE ... WHERE version` guarantees every DBMS, isolation level, and schedule always returns **0** rather than raising an error.

## 5. Rules for Interpreting Updated Row Counts

### 5.1. 1 Row Case

When updating by `PRIMARY KEY` and version:

~~~sql
UPDATE inventory_products
SET
    unit_price = 125.00,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1;
~~~

on a row currently at version 1, **exactly 1 row** is expected.

The application confirms the save succeeded, then adopts the new version returned by the DBMS or re-reads it.

### 5.2. 0 Rows Case

For the SQL above, `0` can mean several things:

- `product_id=101` does not exist;
- The row exists yet `version_no != 1`;
- Another `WHERE` condition failed, e.g. `product_status='ACTIVE'`;
- Row-level security / visibility rules excluded the row from update scope.

**Never blindly assume every `0 row` result means "modified by someone else."** If an API needs to distinguish `404 Not Found` from `409 Conflict`, query current state by key and access permissions, keeping in mind state may continue shifting between queries.

### 5.3. More Than 1 Row Case

If `product_id` is the primary key and `WHERE product_id=? AND version_no=?` is properly bound, an update targeting one product **must never affect more than one row**.

If the API/JDBC reports multiple rows, inspect the SQL, aliases, filters, driver, and key design. For critical operations, treat this as an anomaly rather than "taking the first row."

### 5.4. Returning the New Version with RETURNING

PostgreSQL:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 101
  AND version_no = 1
RETURNING
    product_id,
    unit_price,
    stock_qty,
    version_no,
    updated_at;
~~~

If 1 row returns, the client receives **the new version** directly without guessing by adding 1 in Java. If 0 rows return, the client knows the update predicate did not match.

On engines without PostgreSQL-style `RETURNING`, use affected row counts and dialect-specific fetch mechanisms within a consistent transaction/scope.

## 6. Editing Different Attributes Can Still Conflict

A commonly heard argument:

> A only edits stock, B only edits price; they don't touch the same column so no version check is needed.

This depends on how the application constructs UPDATEs.

### 6.1. Saving the Whole Form from Stale Data Causes Lost Updates

A reads:

~~~text
price=100, qty=10, version=1
~~~

A adjusts stock to 8. B also reads:

~~~text
price=100, qty=10, version=1
~~~

B changes price to 120.

If B submits both price and stale stock:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120,
    stock_qty = 10
WHERE product_id = 101;
~~~

B overwrites A's new stock. That is a **lost update on a field B never intended to edit**.

### 6.2. Targeted Column PATCH Reduces Risk Yet Does Not Always Replace CAS

If B updates only price:

~~~sql
UPDATE inventory_products
SET unit_price = 120.00
WHERE product_id = 101;
~~~

this statement **does not overwrite `stock_qty`**, avoiding clobbering A's stock edit. Still, some updates depend on overall row state:

- New price was computed from old price;
- Product status depends on stock;
- The screen displays multiple fields and the user approves the whole record;
- A business rule requires price and stock changes to share version progression.

So the question is not just "do they write the same column?", but **"which state was the write decision based on, and which fields must stay consistent together?"**

### 6.3. Row-Level Versions Can Trigger Conservative Conflicts

If updating any column bumps `version_no`, A editing stock causes B's stale-version price edit to be rejected—even when both changes could merge safely.

This is a **deliberate trade-off** of a row-wide version token:

- Pros: simple, protects whole-row consistency.
- Cons: can flag conflicts on independent edits.
- Business fix: re-read, merge non-conflicting fields, and resubmit with the new version.

If a system truly requires independent high-throughput updates across distinct domains, consider per-domain version tokens, event sourcing, or vertical table splitting. Do not add that complexity prematurely.

## 7. What Must the Application Do After a Conflict?

### 7.1. Never Auto-Overwrite with "Last Writer Wins"

When an update returns 0 rows, a dangerous workaround is dropping the version guard and retrying:

~~~sql
-- NEVER DO THIS: dropping the guard after detecting a conflict.
UPDATE inventory_products
SET
    unit_price = 120.00,
    stock_qty = 10
WHERE product_id = 101;
~~~

That command performs the exact overwrite `version_no` was introduced to prevent.

### 7.2. Re-Read, Explain Changes, Let the User Decide

Suppose client B holds:

~~~text
Opened snapshot: price=100, qty=10, version=1
B wants:         price=120, qty=10
~~~

After A's update, re-read:

~~~text
Current record:  price=100, qty=8, version=2
~~~

B can propose a merge:

~~~text
Keep A's new stock:       qty=8
Apply B's desired price:  price=120
New expected version:     2
~~~

A new CAS command:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    stock_qty = 8,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 2
RETURNING product_id, unit_price, stock_qty, version_no;
~~~

If no other update intervened, the result is `price=120`, `qty=8`, `version=3`.

**This is a brand-new request built on fresh data**, not a blind retry of the old payload. If a third party updated between B's re-read and save, the new CAS still safely returns 0 rows.

### 7.3. Three Conflict Resolution Policies

| Policy | How It Works | When Appropriate |
| --- | --- | --- |
| Reject and ask to reload | Return conflict without writing | Records requiring human review |
| Controlled merge | Read new version, diff fields, build new patch | Independent attributes with clear merge rules |
| Recompute business operation | Load fresh state, re-verify invariants, run new CAS | Stock, quotas, balances, or algorithmic adjustments |

Not every conflict can merge automatically. For monetary amounts, permissions, balances, or decisions approved against old state, re-confirmation is usually required.

## 8. JDBC: Implementing Compare-and-Swap Safely

### 8.1. Java Pattern Using PreparedStatement

Example updating price and stock of product 101 against a read version:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class ProductRepository {

    public static boolean updateIfVersionMatches(
            Connection connection,
            long productId,
            long expectedVersion,
            BigDecimal newPrice,
            int newQuantity) throws SQLException {

        String sql = """
            UPDATE inventory_products
            SET unit_price = ?,
                stock_qty = ?,
                version_no = version_no + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ?
              AND version_no = ?
            """;

        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {

            ps.setBigDecimal(1, newPrice);
            ps.setInt(2, newQuantity);
            ps.setLong(3, productId);
            ps.setLong(4, expectedVersion);

            int affected = ps.executeUpdate();

            if (affected == 1) {
                return true;
            }
            if (affected == 0) {
                return false;
            }

            throw new IllegalStateException(
                "Unexpected row count: " + affected
            );
        }
    }
}
~~~

This snippet returns `true` if **exactly one row** updated and `false` if **no row matched**. It **does not distinguish** deleted rows, stale versions, or other filters on its own.

Key points:

- `productId`, `expectedVersion`, price, and stock are bound as parameters—never concatenated into SQL.
- `version_no = version_no + 1` is computed **at the database**, never trusting a new version guessed by the client.
- `WHERE version_no = ?` uses **the version the client observed before editing**.
- Never treat `affected == 0` as success when the contract requires detecting stale writes.
- `SQLException` must still be handled for deadlocks, serialization, constraints, disconnects, or other errors.

### 8.2. Affected Row Counts Across Drivers

DBMSs/drivers can differ on "matched rows" vs. "changed rows," notably MySQL when setting identical values. In this pattern, however, **every successful CAS increments `version_no`**, so a matched row always undergoes an actual change, making row-count checks less ambiguous.

Still, verify your JDBC driver contract, settings, and trigger behavior. Never assume `affected = 1` means the whole transaction **committed** if the connection uses manual transactions.

### 8.3. Who Owns the Transaction and Commit?

The method above **does not call commit**. If `autoCommit=true`, the driver commits the single statement. If `autoCommit=false`, an outer coordinator must commit or roll back.

Handling multiple related steps:

~~~java
boolean oldAutoCommit = connection.getAutoCommit();
connection.setAutoCommit(false);

try {
    boolean updated = ProductRepository.updateIfVersionMatches(
        connection,
        101L,
        1L,
        new BigDecimal("120.00"),
        8
    );

    if (!updated) {
        connection.rollback();
        throw new IllegalStateException(
            "Product changed or no longer exists"
        );
    }

    // Other related modifications in the same transaction.

    connection.commit();
} catch (SQLException | RuntimeException e) {
    connection.rollback();
    throw e;
} finally {
    connection.setAutoCommit(oldAutoCommit);
}
~~~

This is a conceptual transaction-boundary example. In production apps, connection lifecycle, rollback failures, pooling, and restoring `autoCommit` belong in infrastructure or framework transaction managers rather than duplicating this boilerplate everywhere.

### 8.4. Using RETURNING in PostgreSQL to Receive the New Version

When targeting PostgreSQL directly:

~~~java
String sql = """
    UPDATE inventory_products
    SET unit_price = ?,
        stock_qty = ?,
        version_no = version_no + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE product_id = ?
      AND version_no = ?
    RETURNING version_no
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new BigDecimal("120.00"));
    ps.setInt(2, 8);
    ps.setLong(3, 101L);
    ps.setLong(4, 1L);

    try (java.sql.ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            long newVersion = rs.getLong("version_no");
            System.out.println(newVersion);
        } else {
            System.out.println("Conflict or not found");
        }
    }
}
~~~

With initial version 1 and one successful update, the output is version 2. Inside a manual transaction, you still must commit before reporting durable persistence per application contract.

## 9. Transaction Isolation and Optimistic Locking

### 9.1. READ COMMITTED Does Not Protect Stale Forms Automatically

In PostgreSQL, `READ COMMITTED` gives each statement an up-to-date snapshot per its rules. It has no idea a user opened a web form **ten minutes ago**.

Even if the app ran:

~~~sql
BEGIN;
SELECT ... WHERE product_id = 101;
COMMIT;
~~~

and opened a new transaction when the user clicked Save, stale data still overwrites newer data if the UPDATE filters only by ID.

**Version checks protect across multiple requests and transactions**, making them ideal for web/mobile forms and asynchronous workers.

### 9.2. REPEATABLE READ / SERIALIZABLE Detect Conflicts Yet Do Not Replace App Design

Stronger isolation rejects certain conflicting write schedules via serialization failures. However:

- Form read in transaction A, user waits, then writes in transaction B: transaction B's isolation has no knowledge of what A read unless the version/condition is carried across.
- Serializable transactions typically require **whole-transaction retry** logic on serialization failures.
- Stronger isolation carries overhead/contention and varies across DBMSs.
- Never claim a single isolation level eliminates "all application lost updates" without inspecting transaction scope and actual statements.

### 9.3. Optimistic Locking vs. Pessimistic Locking

| Characteristic | Optimistic Version Check | Pessimistic Row Locking |
| --- | --- | --- |
| Core idea | Holds no long lock while user thinks; checks version on write | Locks/limits concurrent writes from read time onward |
| Typical SQL | `UPDATE ... WHERE id=? AND version=?` | `SELECT ... FOR UPDATE` on supporting DBMSs |
| On conflict | 0 rows or transaction error; client handles | Other transactions wait / time out / deadlock |
| Best suited for | Web forms, low contention, decoupled requests | Short read-then-write transactions needing exclusive row access |
| Risks | Conflicts must be resolved properly; all write paths must bump version | Long locks, contention, deadlocks, timeouts |
| What it cannot do | Does not protect multi-row invariants alone | Does not enforce app policy if wrong row set is locked |

PostgreSQL:

~~~sql
BEGIN;

SELECT
    product_id, unit_price, stock_qty, version_no
FROM inventory_products
WHERE product_id = 101
FOR UPDATE;

-- Validate and write inside the same transaction.

COMMIT;
~~~

`FOR UPDATE` locks the selected row within the transaction per PostgreSQL mechanics. Never hold a transaction/row lock open while a user edits a form—which is precisely why optimistic locking is so valuable.

### 9.4. Can Both Be Combined?

Yes. A transaction can use a row lock to coordinate a short multi-step sequence while still checking version to reject payloads built from stale pre-transaction reads. Still, **do not apply both blindly to every query**; pick based on expected contention, transaction length, and domain rules.

## 10. Inventory: Checking Version Alongside Business Conditions

### 10.1. Never Oversell Available Stock

Product 101 has `stock_qty=10`, `version_no=1`. To deduct 3 units:

~~~sql
UPDATE inventory_products
SET
    stock_qty = stock_qty - 3,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 101
  AND version_no = 1
  AND stock_qty >= 3
  AND product_status = 'ACTIVE'
RETURNING product_id, stock_qty, version_no;
~~~

If successful, new stock is 7 and new version is 2.

The `WHERE` conditions check:

- `product_id=101`: right product;
- `version_no=1`: expected observed version;
- `stock_qty>=3`: sufficient stock;
- `product_status='ACTIVE'`: eligible for sale per example policy.

If 0 rows update, it could be insufficient stock, stale version, invalid status, or missing row. The app must re-read and classify accurately.

### 10.2. When Is Reading Version First Unnecessary for Stock Deduction?

An atomic statement such as:

~~~sql
UPDATE inventory_products
SET
    stock_qty = stock_qty - 3,
    version_no = version_no + 1
WHERE product_id = 101
  AND stock_qty >= 3
  AND product_status = 'ACTIVE';
~~~

can suffice for a business rule meaning **"deduct 3 from current state as long as stock suffices,"** where the user did not approve a specific pre-read stock snapshot.

Crucially, the subtraction and sufficient-stock check sit in **one atomic UPDATE**, avoiding client read–modify–write from stale stock. Still:

- This does not mean "sell only if the row still matches the exact version the user saw."
- It still needs duplicate-request protection so retries do not deduct 3 twice.
- It does not automatically manage related order, payment, and event-log writes.

**Version checks do not replace stock guards; stock guards do not replace version checks in every UI flow.** Use one or both per business contract.

### 10.3. Version Checks Do Not Prevent Double Deductions Alone

Suppose a worker deducts 3 successfully yet loses connection before receiving the response. If the worker reads the new version and **automatically deducts another 3**, the system deducts twice even though every CAS succeeded technically.

That is a **request idempotency** problem, not a lost update. Financial/inventory flows require unique request keys or event IDs persisted atomically alongside the state mutation.

## 11. Multi-Operation Transactions That Must Stay Synchronized

### 11.1. Updating Only the Product Is Not Enough for Sales

In a sales app, placing an order may need to:

1. Create the order;
2. Deduct inventory;
3. Write event/audit rows;
4. Record processing status.

If inventory updates succeed and order creation fails, data becomes inconsistent.

An appropriate single-database pattern:

~~~sql
BEGIN;

-- 1. Insert request/order with unique business key.
-- 2. Conditional UPDATE on stock with version and stock guard.
-- 3. If affected rows != 1, ROLLBACK.
-- 4. Insert/update related rows.
-- 5. COMMIT if everything succeeded.

COMMIT;
~~~

This is a flow outline, not runnable SQL; order-table inserts are omitted to focus on CAS.

### 11.2. When the CAS UPDATE Step Does Not Match

Inside a transaction:

~~~sql
BEGIN;

UPDATE inventory_products
SET
    stock_qty = stock_qty - 3,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1
  AND stock_qty >= 3
RETURNING product_id, stock_qty, version_no;
~~~

If `RETURNING` yields no rows, the application must **roll back the entire transaction** rather than creating an order without deducting inventory:

~~~sql
ROLLBACK;
~~~

Never `COMMIT` dependent business steps when the core conditional mutation failed to apply, unless an explicit compensation policy exists.

### 11.3. CAS Protects Individual Rows, Not Multi-Row Invariants

Suppose a rule caps the combined limit of two accounts at 100. Two transactions update **two different rows**, each passing its own version check, yet the combined sum violates the cap because each checked the total from an old snapshot.

This is a **cross-row invariant** or *write skew* risk. A per-row version column does not enforce multi-row sum constraints by itself.

Use one or more appropriate mechanisms:

- Expressible DBMS constraints;
- Conditionally updating a shared parent/quota row;
- Locking the row set / lock ordering;
- `SERIALIZABLE` isolation with retries;
- Verified transactional workflows.

**Single-row optimistic locking does not replace transaction isolation theory.**

## 12. Version Must Be Maintained Across Every Write Path

### 12.1. The Hole Created by One UPDATE That Skips Bumping Version

Suppose the web app uses:

~~~sql
UPDATE inventory_products
SET
    unit_price = ?,
    version_no = version_no + 1
WHERE product_id = ?
  AND version_no = ?;
~~~

yet an admin job runs:

~~~sql
-- Dangerous if business rules require every edit to change version:
UPDATE inventory_products
SET unit_price = 150.00
WHERE product_id = 101;
~~~

The admin job modified price **without incrementing version**. A client holding the old version can now pass CAS and overwrite the admin price.

If you adopt manual version tracking, every write path—APIs, batch jobs, migrations, admin panels, support scripts, imports—must follow the same version policy.

### 12.2. Using Triggers to Increment Version Automatically?

Some systems use a `BEFORE UPDATE` trigger to bump version. This reduces the risk of a script forgetting to bump, yet requires careful design:

- If app code also sets `version_no = version_no + 1`, it may **double-increment**.
- Should the trigger bump version when no column actually changed?
- Do triggers fire reliably across all DML/bulk/import paths?
- How does the driver/`RETURNING` read the new version?
- Do all write paths still enforce `WHERE version_no = ?`?

**Auto-incrementing version does not replace the client UPDATE's version comparison predicate.** An unguarded script allowed to write can still overwrite other edits; a trigger only ensures stale-token clients detect the change afterward.

### 12.3. JPA/Hibernate `@Version`

In Java Persistence API (JPA/Jakarta Persistence), declare a version field:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
public class InventoryProduct {

    @Id
    private Long productId;

    private BigDecimal unitPrice;

    private Integer stockQty;

    @Version
    private Long versionNo;

    // getters/setters omitted.
}
~~~

When managed properly in its lifecycle, the ORM includes the version predicate in updates and increments version per provider strategy, conceptually:

~~~sql
UPDATE inventory_products
SET
    unit_price = ?,
    stock_qty = ?,
    version_no = ?
WHERE product_id = ?
  AND version_no = ?;
~~~

When the row no longer matches the version, the ORM throws an optimistic-locking exception on flush/commit per API/provider rules.

Watch out for:

- Exact column/table mapping (e.g. `version_no`) per naming strategy.
- Never manually incrementing the `@Version` field in entity code when the provider manages it.
- Bulk JPQL/native SQL updates or non-ORM writes **bypass automatic version checks**; guard/bump manually per rules.
- Transaction, flush, and exception timing depend on the provider.
- Never assume `@Version` protects hand-written SQL in another subsystem.

### 12.4. When Should Version Increment?

Standard design: increment version on every **meaningful business change**. Still, decide explicitly on edge cases:

- Does a heartbeat touching only `updated_at` count as a new version?
- Should writing the identical value to a column bump version?
- Should internal metadata not shown on UI screens invalidate user forms?
- Must soft deletes increment version?
- Do audit columns or triggers trigger automatic bumps?

Rules must be **consistent and documented**. If a change affects client decisions, the token should generally change.

## 13. Version-Conditioned DELETE and Soft Delete

Not only UPDATEs—deletions can also wipe out a record someone else just edited.

### 13.1. Version-Conditioned Hard DELETE

PostgreSQL:

~~~sql
DELETE FROM inventory_products
WHERE product_id = 101
  AND version_no = 1
RETURNING product_id, version_no;
~~~

If the row is already at version 2, **0 rows** are deleted instead of erasing edits another user just saved.

**Caution:** this is a destructive example. Run only inside a test transaction with rollback or on disposable demo data:

~~~sql
BEGIN;

DELETE FROM inventory_products
WHERE product_id = 101
  AND version_no = 1
RETURNING product_id;

ROLLBACK;
~~~

### 13.2. Version-Conditioned Soft Delete

A table with `deleted_at` or `is_deleted` can soft-delete via CAS:

~~~sql
-- Hypothetical example assuming products table with is_deleted, version_no:
UPDATE products
SET
    is_deleted = TRUE,
    version_no = version_no + 1
WHERE product_id = :id
  AND version_no = :expected_version
  AND is_deleted = FALSE;
~~~

`products` is a hypothetical table name, not Section 2's `inventory_products`. This pattern also requires policies for edits against soft-deleted rows, default query filters, and restore permissions.

### 13.3. DELETE Then Re-INSERT with the Same ID: ABA Hazard

If a row is deleted and recreated with **the same ID and initial version**, an old client sees the identical `(id, version)` pair and mistakes it for the original entity.

This is the *ABA* problem: state moves from A to B and back to A, fooling a naive equality check into missing intermediate history.

In systems needing strong identity protection:

- Never reuse entity identifiers;
- Use fresh UUIDs/IDs or a non-reusable **generation token**;
- Never reset versions of the same entity on restore/import;
- Define explicit delete–restore lifecycles.

An integer version column is a useful concurrency token, not a substitute for **row identity guarantees**.

## 14. Integer Version vs. Timestamp / `rowversion`

### 14.1. Monotonically Increasing BIGINT

Pattern:

~~~sql
version_no BIGINT NOT NULL DEFAULT 1
~~~

Pros:

- Readable and easy to reason about;
- Exact comparison without clock-precision rounding;
- Each update increments simply via `version_no = version_no + 1`;
- Fits CAS cleanly when all write paths comply.

Cons:

- Every meaningful update must bump version;
- Finite integer range (avoid overflow at limits);
- Requires care during data resets, imports, and restores.

### 14.2. `updated_at` Is a Poor CAS Token If Used Naively

An attempted design:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 101
  AND updated_at = :timestamp_da_doc;
~~~

Carries several risks:

- Timestamps have **finite resolution**; two updates can store the identical value.
- Clients can truncate precision or misconvert time zones.
- PostgreSQL `CURRENT_TIMESTAMP` returns transaction start time; two updates in the same transaction share the exact same timestamp.
- Not every write path updates `updated_at`.
- Driver comparison and JSON serialization/deserialization are far trickier than exact integers.

Without a compelling reason, **integer versions or engine-native concurrency tokens** are much more reliable than application timestamps.

### 14.3. SQL Server `rowversion`

SQL Server provides the `rowversion` data type, generating binary values automatically updated by the engine whenever a row is modified:

~~~sql
-- SQL Server: separate example table.
CREATE TABLE dbo.product_versions (
    product_id BIGINT NOT NULL PRIMARY KEY,
    unit_price DECIMAL(12, 2) NOT NULL,
    rv ROWVERSION
);
~~~

The client reads `rv` and passes it in the predicate:

~~~sql
-- SQL Server; @expected_rv is the previously read binary token.
UPDATE dbo.product_versions
SET unit_price = @new_price
OUTPUT INSERTED.rv
WHERE product_id = @product_id
  AND rv = @expected_rv;
~~~

If `0 rows`, the version token changed or the row is missing.

Remember that **SQL Server `rowversion` is not a date/time** and must not be treated as a timestamp; it is a system version counter. Do not use `timestamp` in SQL Server to store creation/update times, as that legacy keyword is merely a synonym for `rowversion`.

### 14.4. Can a Random UUID Serve as a Token?

A unique token rotated on every update can also drive compare-and-swap:

~~~text
WHERE id = expected_id AND token = expected_token
SET token = newly_generated_unique_token
~~~

This avoids assuming sequential counters, yet requires collision-free token generation across all write paths. Never trust a client-supplied UUID token if clients could replay or forge arbitrary tokens.

## 15. SQL Dialect Comparison Across DBMSs

The CAS concept is universal, while return mechanisms, token types, and transaction details vary.

### 15.1. PostgreSQL

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 101
  AND version_no = 1
RETURNING product_id, unit_price, version_no;
~~~

`RETURNING` emits the updated row or nothing on mismatch. Both validation and version bump occur in one statement. Under high isolation, handle serialization failures per transaction policy.

### 15.2. MySQL / InnoDB

MySQL uses similar syntax without PostgreSQL-style `RETURNING` on standard MySQL versions:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = 101
  AND version_no = 1;
~~~

Then inspect affected rows via driver or:

~~~sql
SELECT ROW_COUNT();
~~~

`ROW_COUNT()` reports changed vs. matched rows per driver flags and settings; here, bumping version guarantees a real change whenever matched. To fetch the new version, re-SELECT inside an appropriate transaction, accounting for consistency and concurrent updates.

With InnoDB, transactions and row locks are supported. Never assume non-transactional MySQL storage engines behave like InnoDB.

### 15.3. SQL Server

T-SQL with an integer version column:

~~~sql
UPDATE dbo.inventory_products
SET
    unit_price = @new_price,
    version_no = version_no + 1,
    updated_at = SYSDATETIME()
OUTPUT
    INSERTED.product_id,
    INSERTED.version_no
WHERE product_id = @product_id
  AND version_no = @expected_version;
~~~

`OUTPUT INSERTED.version_no` returns the new token upon successful update. Watch restrictions around triggers and `OUTPUT INTO` depending on schema. With `rowversion`, compare and return the engine-managed binary token as in Section 14.3 instead of incrementing manually.

### 15.4. SQLite

SQLite uses the same integer-version CAS pattern:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1;
~~~

SQLite supports `RETURNING` starting in version **3.35.0**, so on modern versions you can append:

~~~sql
RETURNING product_id, unit_price, version_no;
~~~

SQLite uses single-writer serialization/locking per engine rules. If the app receives `SQLITE_BUSY`/`SQLITE_BUSY_SNAPSHOT` or lock errors, handle transactions/retries properly—do not only check 0 vs. 1 rows.

### 15.5. Oracle

Oracle pattern with bind variables:

~~~sql
UPDATE inventory_products
SET
    unit_price = :new_price,
    version_no = version_no + 1,
    updated_at = SYSTIMESTAMP
WHERE product_id = :product_id
  AND version_no = :expected_version;
~~~

The application inspects updated row counts. Oracle also supports `RETURNING ... INTO` via drivers/PLSQL:

~~~sql
UPDATE inventory_products
SET
    unit_price = :new_price,
    version_no = version_no + 1
WHERE product_id = :product_id
  AND version_no = :expected_version
RETURNING version_no INTO :out_version;
~~~

Binding OUT parameters and handling 0 rows depend on the Oracle runtime environment. Never copy PostgreSQL's `RETURNING version_no` verbatim into Oracle.

### 15.6. Summary Table

| DBMS | CAS Predicate | Obtaining New Version | What to Verify |
| --- | --- | --- | --- |
| PostgreSQL | `WHERE id=? AND version_no=?` | `RETURNING` | Isolation, serialization failures |
| MySQL/InnoDB | `WHERE id=? AND version_no=?` | Row count + SELECT/API | Driver affected-row semantics, transactional engine |
| SQL Server | `WHERE id=@id AND version_no=@v` or `rv=@token` | `OUTPUT INSERTED...` | `rowversion` type, triggers |
| SQLite | `WHERE id=? AND version_no=?` | `RETURNING` if version supports | Lock/busy handling, transaction mode |
| Oracle | `WHERE id=:id AND version_no=:v` | `RETURNING ... INTO`/driver | Output binding, isolation |
| MariaDB | Conditional UPDATE pattern | Version-dependent API/dialect | `RETURNING` support, row count, engine |

**Never read this table as a promise that all DBMSs return identical errors under concurrent writes.** It simply shows version conditioning applies broadly whenever tables carry a proper token.

## 16. HTTP APIs: Payload Versions and `If-Match`

### 16.1. Returning Version to Clients on Read

An API can serve:

~~~http
GET /api/products/101
~~~

Conceptual response:

~~~json
{
  "productId": 101,
  "sku": "BK-001",
  "unitPrice": "100.00",
  "stockQty": 10,
  "version": 1
}
~~~

Client edits price and sends:

~~~http
PUT /api/products/101
Content-Type: application/json
~~~

~~~json
{
  "unitPrice": "120.00",
  "stockQty": 10,
  "expectedVersion": 1
}
~~~

The server runs CAS with `WHERE product_id=101 AND version_no=1`. If 0 rows update, the server must never quietly drop the predicate just to "make the save work."

### 16.2. HTTP `ETag` and `If-Match`

Standard HTTP conditional requests return an **ETag** for the representation:

~~~http
HTTP/1.1 200 OK
ETag: "product-101-v1"
Content-Type: application/json
~~~

The client updates only if the resource still matches that version:

~~~http
PUT /api/products/101
If-Match: "product-101-v1"
Content-Type: application/json
~~~

The server maps the token to the validated database version. If the version changed, the precondition fails and HTTP typically returns **`412 Precondition Failed`** for a failed `If-Match`. If the API requires the header yet the client omits it, **`428 Precondition Required`** applies per policy.

For APIs carrying `expectedVersion` in the JSON body instead of HTTP conditional headers, `409 Conflict` is standard for business conflicts. Align `404`, `409`, `412`, and `428` consistently with your API contract and access control rules.

### 16.3. An ETag Is Not Necessarily Just Raw `version_no`

An ETag must accurately represent changes to the **representation** the client is editing. If an API serves varying representations by locale, field projection, or permissions, never invent an oversimplified ETag claiming it is a strong validator across all variants.

A version-based token works when every relevant change to the representation bumps the version and the server issues/validates strong validators per HTTP rules. With `If-Match`, respect **strong comparison** of ETags; never use weak ETags as equivalent update-condition tokens.

### 16.4. APIs Should Return Updated State After a Successful Save

If CAS succeeds, the response can return:

~~~json
{
  "productId": 101,
  "unitPrice": "120.00",
  "stockQty": 8,
  "version": 3
}
~~~

This assumes A updated version 1 → 2, and B then merged and updated version 2 → 3. Never increment version client-side without server confirmation: triggers, ORMs, or DBMSs may govern token rules.

## 17. Retries, Timeouts, and Idempotency

### 17.1. Conflict Does Not Mean "Retry As-Is"

If an update returns 0 rows due to a stale version, retrying **with the same `expectedVersion=1`** keeps returning 0 while the row is at version 2. This signal requires **re-reading state and re-evaluating the decision**.

Never write a loop like:

~~~text
while (updateCount == 0):
    expectedVersion = latestVersion
    update(stalePrice, staleQty)
~~~

because it fetches the new version yet keeps stale values, ultimately overwriting someone else. That is simply a lost update disguised inside a retry loop.

### 17.2. Retrying Serialization/Deadlocks Differs from Business Conflicts

A transaction can fail due to deadlock or serialization error. For **retryable** transient errors, the typical flow is:

1. Roll back the failed transaction.
2. Re-run **the entire operation** on fresh data per business rules.
3. Cap retry attempts with appropriate backoff/jitter.
4. Never retry infinitely when constraints fail or human confirmation is needed.

In PostgreSQL, SQLSTATE `40001` is serialization failure; `40P01` is deadlock detected. Do not catch all `SQLException`s and apply the exact same retry rule.

### 17.3. When Commit Outcome Is Unknown

Suppose a stock-deduction UPDATE commits, yet the client disconnects before receiving the response. If the client retries as a **brand-new sale request**, stock gets deducted a second time.

Version checks alone do not solve this **outcome unknown** scenario. You need a stored and verified **idempotency key / request ID**, e.g.:

~~~sql
CREATE TABLE inventory_actions (
    action_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(100) NOT NULL UNIQUE,
    product_id BIGINT NOT NULL REFERENCES inventory_products(product_id),
    quantity_delta INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

A sale of 3 units carries a unique `request_key`:

~~~text
Request key = SALE-2026-000042
Product     = 101
Delta       = -3
~~~

Design the transaction to record the action and update stock **together once**, while verifying a matching `request_key` carries the identical original payload. Never blindly use `INSERT ... ON CONFLICT DO NOTHING` and still run the stock deduction outside/afterward; a retry could skip inserting the event while still deducting stock again.

### 17.4. Distinguishing Concurrency Control from Idempotency

| Question | Mechanism |
| --- | --- |
| "Is the form I am saving still current?" | Version check / CAS |
| "Two people edited the same row—who wins?" | Conflict policy, version, transaction |
| "Was this exact request already executed?" | Idempotency key / audit log |
| "Is there enough stock to sell?" | Business guard `stock_qty >= n` |
| "Do order creation and stock deduction succeed together?" | Transaction / atomic workflow |

A critical business flow may need **all five mechanisms**. Never force one `version_no` column to answer every question.

## 18. Batch Updates with Multiple Expected Versions

### 18.1. A Batch Can Carry Multiple `(id, expectedVersion)` Pairs

Suppose a client read:

~~~text
product 101, expected_version 1, new_price 110
product 102, expected_version 4, new_price 22
product 103, expected_version 8, new_price 550
~~~

PostgreSQL can use a `VALUES` CTE as the source:

~~~sql
BEGIN;

WITH proposed (
    product_id, expected_version, new_price
) AS (
    VALUES
        (101::BIGINT, 1::BIGINT, 110.00::NUMERIC),
        (102::BIGINT, 4::BIGINT, 22.00::NUMERIC),
        (103::BIGINT, 8::BIGINT, 550.00::NUMERIC)
)
UPDATE inventory_products AS p
SET
    unit_price = proposed.new_price,
    version_no = p.version_no + 1,
    updated_at = CURRENT_TIMESTAMP
FROM proposed
WHERE p.product_id = proposed.product_id
  AND p.version_no = proposed.expected_version
RETURNING p.product_id, p.version_no;

-- Application verifies returned row count and ID set
-- before COMMIT/ROLLBACK.

ROLLBACK;
~~~

If all three still match their versions, three IDs return. Yet if product 102 moved to version 5, row 102 **fails to match** while the remaining rows still update.

**A batch UPDATE can partially update matching rows**, even though the statement itself is atomic over the subset of rows it modifies.

### 18.2. For All-or-Nothing, Verify the Result Set

If business rules demand "all three products update together or none update":

1. Start a transaction.
2. Execute the conditional batch UPDATE.
3. Compare **returned count and ID set** against valid input IDs.
4. If any ID is missing, **ROLLBACK** the entire transaction.
5. **COMMIT** only when every condition matches.

Never conclude the entire batch applied merely because the UPDATE threw no exception.

### 18.3. Batch Sources Must Have Unique Keys

If `proposed` contains two rows with the same `product_id` and different prices, `UPDATE ... FROM` in many engines exhibits non-deterministic/ambiguous source behavior. Before updating, guarantee **at most one proposed update per `product_id`**.

Use a batch staging table with `PRIMARY KEY(product_id)`, or deduplicate and reject conflicting inputs. Never let an UPDATE JOIN arbitrarily pick one of two conflicting edits.

### 18.4. Multi-Row Updates Across Threads Must Avoid Deadlocks

Transactions updating the same rows in opposite orders can deadlock on row locks. Consistent processing order, reasonable batch sizes, and deadlock retries help operations. Still, putting `ORDER BY` on output does not guarantee the engine's internal row-lock acquisition order. Benchmark under your actual DBMS, isolation level, and workload.

## 19. Performance and Index Design

### 19.1. The Primary Key Is Usually the Most Important Filter

CAS query:

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1;
~~~

With `product_id PRIMARY KEY`, the DBMS locates the exact single row via the PK index and checks `version_no`. In most cases **you do not need an extra index on `version_no`** just for this UPDATE.

A composite index `(product_id, version_no)` is not automatically faster because `product_id` is already unique; moreover, it adds index-write overhead on every `version_no` bump.

### 19.2. Frequently Changing Version Columns

Every update incrementing `version_no` adds write/WAL/index maintenance cost and contention on hot rows. If many workers hammer the same row continuously, many CAS attempts fail and retry, amplifying contention.

Optimization is never "remove the version guard." Consider instead:

- Coalescing or serializing operations per key in a queue;
- Moving suitable counters to atomic `UPDATE SET counter=counter+delta WHERE condition`;
- Splitting independent data domains;
- Eliminating unnecessary updates;
- Implementing bounded retries with backoff;
- Measuring conflict rates per table, key, and endpoint.

### 19.3. EXPLAIN and Measurement

PostgreSQL:

~~~sql
EXPLAIN
UPDATE inventory_products
SET
    unit_price = 120.00,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1;
~~~

`EXPLAIN` displays the estimated plan. `EXPLAIN ANALYZE` **actually runs the UPDATE**, so never run it carelessly on production; use a test environment or safe transaction.

Inspect index scans, row locking, rows entering UPDATE, and lock wait behavior. An UPDATE affecting 0 rows due to version mismatch is a business signal, not merely a performance issue.

## 20. Common Mistakes

| Mistake / Misconception | Problem | Proper Practice |
| --- | --- | --- |
| Using only `WHERE id=?` when saving a stale form | Lost update | Add `AND version_no=?` |
| Checking version via separate SELECT then unguarded UPDATE | Race between check and write | Put version predicate inside UPDATE's WHERE |
| Adding version predicate yet forgetting to bump version | Stale clients can still overwrite | Atomically bump token on every write path |
| Client supplies new version and server trusts it | Version can be stale or forged | Server verifies expected token and computes next token |
| Fetching latest version right before saving stale payload | Turns stale write into valid overwrite | Carry the version read alongside the payload |
| Assuming `affected=0` always means conflict | Could be not found, invalid status, or RLS | Classify deliberately |
| Assuming `affected=1` means everything committed | May still be inside an uncommitted transaction | Manage transaction boundaries |
| Blindly retrying same payload with new version | Overwrites recent edits | Re-read, recompute, or ask confirmation |
| Auto-fetching new version in a loop until winning | Ignores business conflicts | Retry only with safe merge/recompute rules |
| Leaving DELETE unguarded | Deletes a record another user just edited | DELETE by id + version |
| Admin scripts/bulk UPDATEs skipping version bump | Hole in stale-write detection | Unify version policy across all write paths |
| ORM `@Version` while native UPDATE skips checks | Native SQL bypasses optimistic locking | Guard/bump manually or use ORM properly |
| Using `updated_at` as CAS token without precision checks | Collisions or rounding bugs | Use dedicated BIGINT or `rowversion` |
| Resetting version on row restore | ABA bug; stale clients mistake new entity for old | Never reuse tokens/identities |
| Letting version checks replace stock checks | Can oversell if logic errs | Keep `stock_qty>=n` guard |
| Letting CAS replace idempotency | Retries can double-deduct money/stock | Use request keys and atomic transactions |
| Assuming per-row version protects multi-row invariants | Write skew | Use constraints/locks/`SERIALIZABLE` |
| Committing batch UPDATE even when 1 row missed | Partial update when all-or-nothing required | Verify returned ID set; roll back if incomplete |
| Duplicate IDs in `UPDATE ... FROM` source | Ambiguous target update | Deduplicate / enforce unique source |
| Adding indexes on version for every UPDATE | Extra write overhead for little gain | Rely on PK and measure with EXPLAIN |
| Assuming all concurrency errors return 0 rows | Serialization/deadlock errors throw exceptions | Handle both exceptions and row counts |

## 21. Hands-On Exercises and Answers

Baseline data:

~~~text
ID 101: price=100, qty=10, version=1
ID 102: price= 20, qty= 5, version=4
ID 103: price=500, qty= 2, version=8
~~~

For exercises modifying data, run inside a PostgreSQL transaction and `ROLLBACK` to restore initial state. Never run directly on production.

### Exercise 1 — Detecting Lost Updates

A and B both read product 101 with `price=100, qty=10`. A writes `qty=8`; B writes `price=120, qty=10` using `UPDATE ... WHERE product_id=101` without a version check. What can happen?

**Answer:** if B writes after A, data becomes `price=120, qty=10`; A's stock edit is overwritten. SQL raises no error because both UPDATEs match the primary key validly.

### Exercise 2 — Writing Version-Conditioned CAS

Update product 101 to price 120 and stock 8, only if `version_no=1`; increment version in the same statement.

**Answer:**

~~~sql
UPDATE inventory_products
SET
    unit_price = 120.00,
    stock_qty = 8,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1
RETURNING product_id, unit_price, stock_qty, version_no;
~~~

If still at version 1, result is `120,8,2`. If version already changed, `RETURNING` is empty.

### Exercise 3 — Two Clients with the Same Version

A and B both hold `expectedVersion` 1. A updates successfully and commits, setting version to 2. B then sends its CAS with `expectedVersion` 1. In PostgreSQL `READ COMMITTED` after A's commit, how many rows does B update?

**Answer:** **0 rows** because `version_no=1` no longer matches. When running truly concurrently at other isolation levels, also be prepared for serialization/deadlock errors depending on timing.

### Exercise 4 — Why Must Version Increment?

A developer writes:

~~~sql
UPDATE inventory_products
SET unit_price = 120.00
WHERE product_id = 101
  AND version_no = 1;
~~~

Why is this insufficient?

**Answer:** this statement does not increment version, so the row stays at version 1 after updating; another client holding version 1 can still overwrite it. Add `version_no = version_no + 1` or an equivalent token mutation.

### Exercise 5 — 0 Rows Is Not Always a Stale Version

A CAS query returns 0 rows. Give three possible causes.

**Answer:** row does not exist; version mismatch; another condition such as `product_status='ACTIVE'` or `stock_qty>=n` failed. Permissions / row-level security can also exclude the row.

### Exercise 6 — Merging Two Independent Edits

After A lowered stock from 10 to 8 (version 2), B wants to raise price from 100 to 120. What must B save to avoid losing the new stock?

**Answer:** re-read current row `(price=100,qty=8,version=2)`, merge into `(120,8)`, and run CAS with `expectedVersion` 2. If successful, the row becomes `(120,8,version=3)`.

### Exercise 7 — Conditional Sale

Product 101 has stock 10, version 1. Write a query deducting 3 if stock suffices, product is ACTIVE, and version has not changed.

**Answer:**

~~~sql
UPDATE inventory_products
SET
    stock_qty = stock_qty - 3,
    version_no = version_no + 1
WHERE product_id = 101
  AND version_no = 1
  AND stock_qty >= 3
  AND product_status = 'ACTIVE'
RETURNING stock_qty, version_no;
~~~

If successful, `stock_qty=7` and `version_no=2`. If 0 rows, classify the cause instead of assuming the sale succeeded.

### Exercise 8 — Is `expectedVersion` Always Required When Deducting Stock?

A system only wants to "deduct 3 if enough stock remains at write time," without requiring clients to have read prior state. What can it do?

**Answer:** use `UPDATE ... SET stock_qty=stock_qty-3 WHERE product_id=? AND stock_qty>=3` as one atomic statement inside a DBMS transaction. Still increment version if other clients rely on version tokens, and use an idempotency key so retries do not deduct twice.

### Exercise 9 — Updating via JDBC

With `PreparedStatement`, list the four parameters to bind for updating price and stock with version check.

**Answer:** `newPrice` (`BigDecimal`), `newStockQty` (`int`), `productId` (`long`), `expectedVersion` (`long`), matching placeholder order. Check `executeUpdate() == 1` to confirm a single-row update; `0` requires handling not found or stale version.

### Exercise 10 — Non-Overwriting DELETE

Write a PostgreSQL DELETE for product 102 only if `version_no=4`.

**Answer:**

~~~sql
BEGIN;

DELETE FROM inventory_products
WHERE product_id = 102
  AND version_no = 4
RETURNING product_id;

ROLLBACK;
~~~

If version changed away from 4, the row is not deleted. Run DELETE cautiously inside controlled scope since it is destructive.

### Exercise 11 — Admin Script Skipping Version Increment

The API uses version checks, yet a batch job runs `UPDATE inventory_products SET unit_price=... WHERE product_id=101` without bumping version. Why is that dangerous?

**Answer:** old forms keep the unchanged version, pass CAS, and overwrite the batch job's price. Every write path must enforce a unified version policy.

### Exercise 12 — Can Timestamps Replace Integers?

Someone proposes using `updated_at=CURRENT_TIMESTAMP` as the CAS token instead of `version_no`. Name two risks.

**Answer:** timestamps have limited precision and can remain identical between two updates; clients/drivers can round or misconvert time zones. In PostgreSQL, `CURRENT_TIMESTAMP` returns the same value across multiple statements inside one transaction. `BIGINT` versions are much more reliable for exact comparison.

### Exercise 13 — CAS and Duplicate Requests

A request selling 3 units committed yet the response was lost. The client creates a new request deducting 3 with the fresh version. Does the version check prevent the second sale?

**Answer:** not necessarily. Both deductions can succeed sequentially under different versions. An idempotency key identifying the same request plus an atomic transaction logging the action and updating stock are needed to prevent duplicate effects.

### Exercise 14 — Partial Batch

A batch aims to update IDs 101/102/103 with versions 1/4/8. Before execution, ID 102 moved to version 5. How many rows can the conditional batch UPDATE modify?

**Answer:** it modifies **2 rows** (101 and 103), while 102 does not match. If business rules require all-or-nothing, compare the returned ID set and roll back the transaction whenever any row is missing.

### Exercise 15 — JPA `@Version`

Why is adding `@Version` to an entity insufficient when the project also executes bulk native SQL updates?

**Answer:** the ORM manages versions only for lifecycle-managed entity operations; native SQL or bulk updates bypass automatic optimistic-locking logic. Ensure every write path checks/bumps version per contract.

### Exercise 16 — Isolation Level

Two users edit the same web form, where reading and saving happen in separate requests/transactions. Does setting the save transaction to `SERIALIZABLE` detect that the form is stale?

**Answer:** no. The save transaction has no record of what the earlier read transaction saw unless the token/state is passed along. You need `expectedVersion` or HTTP preconditions; isolation ensures consistency within the active transaction and may raise serialization errors.

### Exercise 17 — HTTP Conditional Request

A client sends `If-Match: "product-101-v1"` while the server is at version 2. Under HTTP precondition semantics, which status code fits?

**Answer:** `412 Precondition Failed`. If the API requires `If-Match` and the client omits it, use `428 Precondition Required` per policy; for body-version conflicts, `409 Conflict` is standard. Keep the API contract consistent.

### Exercise 18 — ABA

A row is DELETEd and a new row is inserted with the same `product_id=101` and `version_no=1`. What issue can hit an old client holding `(101,1)`?

**Answer:** the old token looks identical to the new token even though entity identity/lifecycle changed (*ABA*). Never reuse IDs/tokens ambiguously; use generation tokens or non-reused identifiers for strong protection.

### Exercise 19 — Classifying Safe Retries

Classify each case:

- A. UPDATE returns 0 due to stale version;
- B. Transaction raises serialization failure;
- C. UPDATE rejected by CHECK due to negative price;
- D. Connection drops after sending stock deduction, commit status unknown.

**Suggested answers:**

- A: re-read and resolve merge/conflict; never blindly retry stale payload.
- B: roll back and consider bounded retries of **the entire transaction** on fresh data.
- C: fix/reject bad input; retrying the same request will not fix it.
- D: query status by idempotency key/request log; never treat it as a brand-new sale request.

### Exercise 20 — Designing a Product Editing Flow

Describe an API allowing users A and B to edit the same product without overwriting each other.

**Suggested answer:**

1. `GET` returns product data plus `version_no` or ETag.
2. Client retains the token bound to the loaded data.
3. `PUT/PATCH` submits edits alongside the expected token.
4. Server validates input and executes `UPDATE ... WHERE id=? AND version=? SET version=version+1`.
5. On 1 row: commit and return fresh data/token.
6. On 0 rows: distinguish not found vs. conflict per permissions/state and return a structured error.
7. Client shows fresh data to the user for merge/resolution if appropriate.
8. For side effects/retries, add idempotency keys and transactional tracking.

## 22. Implementation Checklist

Before finalizing a version-check mechanism, verify:

1. **Identity key:** Is there a strong `PRIMARY KEY`/`UNIQUE` selecting exactly one row?
2. **Token:** Is the version column non-`NULL`, non-reusable, and wide enough?
3. **Read:** Does the client fetch **the version together with the data** when displaying?
4. **Write:** Is `WHERE id=? AND version=?` directly inside the UPDATE/DELETE?
5. **Bump:** Does the token change inside the same write/trigger consistently?
6. **All write paths:** Do ORMs, native SQL, admin tools, migrations, and background jobs comply?
7. **Row count:** Are 0, 1, and unexpected counts handled cleanly alongside transaction commit?
8. **Conflict:** Does the app inform users, re-read, and merge per business rules?
9. **Retry:** Are business conflicts, serialization failures, deadlocks, and data errors distinguished?
10. **Idempotency:** Are duplicate requests prevented from running twice?
11. **Business conditions:** Are `stock_qty>=n`, status, authorization, and tenant guards included?
12. **Batches:** Is the full ID set checked if all-or-nothing is required?
13. **Multi-row invariants:** Are constraints/locks/isolation added beyond row versions where needed?
14. **API:** Are versions/ETags clear, error codes consistent, and conflict payloads helpful?
15. **DBMS:** Are `RETURNING`/`OUTPUT`/rowcount, isolation, and token behaviors verified on the target engine/version?
16. **Monitoring:** Are conflict rates, deadlocks, retries, and version errors logged without leaking sensitive data?

## 23. Summary

**Version-conditioned updates** solve a specific hazard: users or jobs writing from **stale state** and accidentally wiping out someone else's changes.

Core pattern:

~~~sql
UPDATE inventory_products
SET
    unit_price = :new_price,
    stock_qty = :new_qty,
    version_no = version_no + 1
WHERE product_id = :id
  AND version_no = :expected_version;
~~~

- If **exactly one row** updates, the token matched and the database applied the edit—provided the transaction commits cleanly.
- If **zero rows** update, never silently overwrite. The row may be missing, the version may have changed, or a business condition failed.
- If a **transaction error** occurs, handle it by error type/isolation; do not treat every error as a version conflict.
- If a request is **retried**, protect business idempotency too, especially for money and inventory.

`version_no` works when **both the comparison predicate and the token increment sit inside an atomic write**, every write path obeys the policy, and the application resolves conflicts deliberately.

**Principle to remember:** *never overwrite based on old information; force every UPDATE to prove that the state it relies on is still the current state.*
