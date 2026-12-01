# Executing a Money Transfer or Order Placement in One Transaction

Money transfers and order placements are two classic examples of multi-step database operations that must be treated as **one unified unit of work**. A money transfer may need to debit the source account, credit the destination account, and record a ledger entry. Placing an order may need to create the order, reserve or deduct inventory, insert line items, and initialize payment state.

If one step succeeds while another fails, data can fall into an unacceptable state: money is deducted yet the recipient never receives it; an order exists without reserved stock; stock drops with no corresponding order; or the system sends a success notification even though the transaction rolled back.

A **database transaction** groups related changes into a single unit: all changes commit together or all changes within the transaction roll back. Yet a transaction alone does not solve everything. You still must enforce business invariants, acquire appropriate locks, handle concurrency, guard against duplicate requests, and coordinate with external systems such as payment gateways.

This lesson belongs to the **Hands-on Project** chapter of **Database SQL**. We implement two flows: transferring funds between two accounts and creating a multi-line order. Through these, the lesson connects `BEGIN`/`COMMIT`/`ROLLBACK`, constraints, row locks, isolation levels, idempotency, retries, outbox patterns, and transaction testing.

> **Principle:** place all database changes that must succeed or fail together inside one transaction; check affected row counts and business invariants before committing; only report success after the commit is confirmed.

## 1. Why Are Transactions Needed?

Suppose account A holds 1,000,000 VND and transfers 200,000 VND to account B.

One transfer operation includes:

1. Verify both accounts exist and are active.
2. Verify matching currency and valid transfer amount.
3. Verify account A has sufficient balance.
4. Deduct 200,000 from A.
5. Add 200,000 to B.
6. Record the transfer transaction.
7. Commit.

If step 4 succeeds and step 5 fails, account A must not lose money without B receiving it. If step 5 succeeds and step 6 fails, balances changed without a matching business audit trail.

A transaction makes the database writes in steps 4–6 atomic:

~~~text
BEGIN
  debit account A
  credit account B
  insert transfer record
COMMIT

If any step fails:
ROLLBACK
~~~

Order placement faces the exact same issue:

~~~text
BEGIN
  create order
  reserve/decrease inventory for item 1
  reserve/decrease inventory for item 2
  create order items
  create initial payment state
COMMIT
~~~

If the second product is out of stock after the first product was already reserved, the transaction rolls back so no half-baked order remains.

## 2. ACID in Business Operations

Transactions are commonly explained using the four ACID properties.

| Property | Meaning | Money Transfer / Order Placement Example |
|---|---|---|
| Atomicity | All or none of the transaction's changes take effect | Debit, credit, and ledger write commit together |
| Consistency | The transaction preserves valid invariants/constraints | Non-negative balances, non-negative stock, valid foreign keys |
| Isolation | Concurrent transactions do not produce results violating the chosen isolation level | Two requests cannot spend the same balance or claim the same last item |
| Durability | Once committed, changes persist under DBMS guarantees | Confirmed transfers do not vanish when the application exits normally |

ACID does not guarantee the application's business logic is automatically bug-free. The database enforces only invariants encoded in schemas, constraints, transactions, and queries. If code miscalculates an amount or omits a line item, the transaction will happily commit a technically consistent yet business-incorrect result.

## 3. Transaction Boundaries Must Encompass Related Changes

A transaction must include every database mutation that has to succeed or fail together.

### 3.1. Money Transfers

Within one transaction:

- Deduct source account balance.
- Credit destination account balance.
- Insert the transfer record.
- Insert ledger entries if using double-entry bookkeeping.
- Insert idempotency outcome or outbox events if part of the same flow.

### 3.2. Order Placement

Within one transaction:

- Create the order in the proper initial status.
- Reserve or deduct inventory per policy.
- Insert order line items.
- Record reservation or stock movement rows.
- Record payment intent or internal outbox event.

### 3.3. Do Not Hold Transactions Open Across Slow External Calls

Never open a database transaction and then call a payment gateway, send an email, or invoke a shipping API while holding row locks. Network calls can be slow, time out, or return ambiguous outcomes, holding database locks and increasing deadlocks.

Instead, commit an internal state such as `PENDING`/`RESERVED` along with an outbox event; a worker handles external calls after commit. Section 14 covers this pattern in detail.

## 4. Schema Design for the Money Transfer Example

We use PostgreSQL for illustration.

### 4.1. Accounts Table

~~~sql
CREATE TABLE bank_accounts_lab (
    account_id BIGINT PRIMARY KEY,
    owner_id BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    balance NUMERIC(18, 2) NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    CONSTRAINT ck_bank_accounts_balance
        CHECK (balance >= 0),
    CONSTRAINT ck_bank_accounts_status
        CHECK (status IN ('ACTIVE', 'FROZEN', 'CLOSED'))
);
~~~

Monetary values use `NUMERIC`/`DECIMAL`, never `FLOAT`/`REAL`, because binary floating-point types suffer representation errors. Choose decimal precision and scale according to currency and business rules.

### 4.2. Transfers Table

~~~sql
CREATE TABLE transfers_lab (
    transfer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    from_account_id BIGINT NOT NULL
        REFERENCES bank_accounts_lab(account_id),
    to_account_id BIGINT NOT NULL
        REFERENCES bank_accounts_lab(account_id),
    amount NUMERIC(18, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_transfer_positive_amount
        CHECK (amount > 0),
    CONSTRAINT ck_transfer_different_accounts
        CHECK (from_account_id <> to_account_id),
    CONSTRAINT ck_transfer_status
        CHECK (status IN ('COMPLETED', 'REVERSED'))
);
~~~

`request_id` is an idempotency key generated by the application for a single logical transfer request. `UNIQUE` prevents the same request ID from creating multiple transfers.

### 4.3. Transaction Ledger

In financial systems, storing only current balances is usually insufficient for auditing. A ledger records entries:

~~~sql
CREATE TABLE account_ledger_lab (
    ledger_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transfer_id BIGINT NOT NULL
        REFERENCES transfers_lab(transfer_id),
    account_id BIGINT NOT NULL
        REFERENCES bank_accounts_lab(account_id),
    direction TEXT NOT NULL
        CHECK (direction IN ('DEBIT', 'CREDIT')),
    amount NUMERIC(18, 2) NOT NULL
        CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

A completed transfer creates two entries of equal amount: one `DEBIT` on the source account and one `CREDIT` on the destination account. In this simple model, each transfer writes exactly two ledger rows. Production systems may also require fee accounts, clearing accounts, multi-currency FX rates, pending entries, and reversal entries.

## 5. Loading Sample Data

~~~sql
INSERT INTO bank_accounts_lab
    (account_id, owner_id, currency, balance, status)
VALUES
    (1001, 501, 'VND', 1000000.00, 'ACTIVE'),
    (1002, 502, 'VND',  300000.00, 'ACTIVE'),
    (1003, 503, 'USD',     500.00, 'ACTIVE'),
    (1004, 504, 'VND',       0.00, 'FROZEN');
~~~

Initial state:

| Account | Currency | Balance | Status |
|---:|---|---:|---|
| 1001 | VND | 1,000,000.00 | ACTIVE |
| 1002 | VND | 300,000.00 | ACTIVE |
| 1003 | USD | 500.00 | ACTIVE |
| 1004 | VND | 0.00 | FROZEN |

Transferring 200,000 VND from 1001 to 1002 produces new balances of 800,000 and 500,000 respectively.

## 6. Define Invariants Before Writing SQL

An invariant is a condition that must hold true before and after every valid transaction.

For money transfers:

1. Both accounts must exist.
2. Source and destination accounts must differ.
3. Both accounts must be eligible to transact.
4. Currencies must be compatible under transfer rules.
5. Amount must be strictly positive.
6. Source account must have sufficient balance.
7. Resulting balances must remain non-negative.
8. Net balance change across two same-currency accounts must equal 0 in a zero-fee model.
9. Transfer record and ledger entries must match the balance changes.
10. One logical request may be applied at most once.

For order placement:

1. Customer and shipping address must be valid.
2. Cart must contain at least one item.
3. Each product must be active/sellable with a positive quantity.
4. Totals must be calculated from authoritative server-side prices.
5. Inventory must remain non-negative.
6. Every order line must reference a valid order and product.
7. Order total must match the sum of lines plus fees/taxes minus discounts per policy.
8. Order and payment statuses must follow state machine transitions.
9. Duplicate requests must not create orders or reserve stock twice.

Database constraints should enforce simple invariants expressible via `CHECK`, `NOT NULL`, `UNIQUE`, and `FOREIGN KEY`. Multi-row invariants require transactions, locks, and affected row-count checks.

## 7. Executing a Money Transfer in a PostgreSQL Transaction

The example below walks through the operation sequence. The application must verify each statement's result and roll back if any mandatory step fails.

### 7.1. Start Transaction and Lock Both Accounts

~~~sql
BEGIN;

SELECT account_id, currency, balance, status
FROM bank_accounts_lab
WHERE account_id IN (1001, 1002)
ORDER BY account_id
FOR UPDATE;
~~~

`FOR UPDATE` locks the selected rows until the transaction ends. Two concurrent transfers touching the same account coordinate via the lock rather than reading stale balances and overwriting each other.

`ORDER BY account_id` establishes a consistent lock acquisition order. If one flow transfers `1001 → 1002` and another transfers `1002 → 1001`, both lock account 1001 first and then 1002, reducing deadlocks caused by opposite lock orders.

The application must confirm the query returned exactly two rows, both `ACTIVE`, matching currency, and distinct IDs. If either row is missing or invalid, roll back.

### 7.2. Conditional Debit

~~~sql
UPDATE bank_accounts_lab
SET balance = balance - 200000.00
WHERE account_id = 1001
  AND status = 'ACTIVE'
  AND currency = 'VND'
  AND balance >= 200000.00;
~~~

Check the affected row count:

- 1 row: debit succeeded.
- 0 rows: account does not exist, is inactive, currency mismatches, or balance is insufficient.
- More than 1 row: schema/predicate flaw since `account_id` is the primary key.

Do not proceed to credit if debit did not update exactly one row.

### 7.3. Credit Destination Account

~~~sql
UPDATE bank_accounts_lab
SET balance = balance + 200000.00
WHERE account_id = 1002
  AND status = 'ACTIVE'
  AND currency = 'VND';
~~~

Confirm exactly one row was updated. If the destination account is invalid, roll back the debit too.

### 7.4. Insert Transfer and Two Ledger Entries

~~~sql
INSERT INTO transfers_lab (
    request_id,
    from_account_id,
    to_account_id,
    amount,
    currency,
    status
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    1001,
    1002,
    200000.00,
    'VND',
    'COMPLETED'
)
RETURNING transfer_id;
~~~

Capture the returned `transfer_id`, then:

~~~sql
INSERT INTO account_ledger_lab
    (transfer_id, account_id, direction, amount)
VALUES
    (:transfer_id, 1001, 'DEBIT', 200000.00),
    (:transfer_id, 1002, 'CREDIT', 200000.00);
~~~

The placeholder `:transfer_id` symbolizes the value just retrieved from `RETURNING`; actual bind syntax depends on your driver.

### 7.5. Commit

~~~sql
COMMIT;
~~~

Only after `COMMIT` succeeds does the application return transfer completion. If any mandatory step fails, execute `ROLLBACK`.

### 7.6. Post-Transfer Balances

~~~sql
SELECT account_id, balance
FROM bank_accounts_lab
WHERE account_id IN (1001, 1002)
ORDER BY account_id;
~~~

Result:

| account_id | balance |
|---:|---:|
| 1001 | 800000.00 |
| 1002 | 500000.00 |

The ledger must contain exactly one `DEBIT` of 200,000 on account 1001 and one `CREDIT` of 200,000 on account 1002 for that transfer.

## 8. Money Transfer in Application Code: Checking Row Counts

SQL transactions must be orchestrated by application code or a stored procedure. The Java JDBC example below demonstrates checking each step.

~~~java
public TransferResult transfer(
        long fromId,
        long toId,
        BigDecimal amount,
        String currency,
        UUID requestId) throws SQLException {

    if (fromId == toId) {
        throw new IllegalArgumentException("Accounts must differ");
    }
    if (amount == null || amount.signum() <= 0) {
        throw new IllegalArgumentException("Amount must be positive");
    }

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            // Lock in account_id order so threads acquire locks consistently.
            try (PreparedStatement ps = connection.prepareStatement("""
                    SELECT account_id, currency, balance, status
                    FROM bank_accounts_lab
                    WHERE account_id IN (?, ?)
                    ORDER BY account_id
                    FOR UPDATE
                    """)) {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);

                try (ResultSet rs = ps.executeQuery()) {
                    int found = 0;
                    while (rs.next()) {
                        found++;
                        if (!"ACTIVE".equals(rs.getString("status"))) {
                            throw new IllegalStateException("Account inactive");
                        }
                        if (!currency.equals(rs.getString("currency"))) {
                            throw new IllegalArgumentException("Currency mismatch");
                        }
                    }
                    if (found != 2) {
                        throw new IllegalArgumentException("Account not found");
                    }
                }
            }

            int debited;
            try (PreparedStatement ps = connection.prepareStatement("""
                    UPDATE bank_accounts_lab
                    SET balance = balance - ?
                    WHERE account_id = ?
                      AND status = 'ACTIVE'
                      AND currency = ?
                      AND balance >= ?
                    """)) {
                ps.setBigDecimal(1, amount);
                ps.setLong(2, fromId);
                ps.setString(3, currency);
                ps.setBigDecimal(4, amount);
                debited = ps.executeUpdate();
            }
            if (debited != 1) {
                throw new IllegalStateException("Insufficient funds or invalid source");
            }

            int credited;
            try (PreparedStatement ps = connection.prepareStatement("""
                    UPDATE bank_accounts_lab
                    SET balance = balance + ?
                    WHERE account_id = ?
                      AND status = 'ACTIVE'
                      AND currency = ?
                    """)) {
                ps.setBigDecimal(1, amount);
                ps.setLong(2, toId);
                ps.setString(3, currency);
                credited = ps.executeUpdate();
            }
            if (credited != 1) {
                throw new IllegalStateException("Invalid destination");
            }

            long transferId;
            try (PreparedStatement ps = connection.prepareStatement("""
                    INSERT INTO transfers_lab
                        (request_id, from_account_id, to_account_id,
                         amount, currency, status)
                    VALUES (?, ?, ?, ?, ?, 'COMPLETED')
                    RETURNING transfer_id
                    """)) {
                ps.setObject(1, requestId);
                ps.setLong(2, fromId);
                ps.setLong(3, toId);
                ps.setBigDecimal(4, amount);
                ps.setString(5, currency);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Transfer id was not returned");
                    }
                    transferId = rs.getLong(1);
                }
            }

            try (PreparedStatement ps = connection.prepareStatement("""
                    INSERT INTO account_ledger_lab
                        (transfer_id, account_id, direction, amount)
                    VALUES (?, ?, ?, ?), (?, ?, ?, ?)
                    """)) {
                ps.setLong(1, transferId);
                ps.setLong(2, fromId);
                ps.setString(3, "DEBIT");
                ps.setBigDecimal(4, amount);
                ps.setLong(5, transferId);
                ps.setLong(6, toId);
                ps.setString(7, "CREDIT");
                ps.setBigDecimal(8, amount);
                if (ps.executeUpdate() != 2) {
                    throw new SQLException("Expected two ledger entries");
                }
            }

            connection.commit();
            return new TransferResult(transferId, "COMPLETED");
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw ex;
        }
    }
}
~~~

This is an illustrative example whose exception types and transaction management should be adapted to your framework. In pooled environments, ensure the pool resets connection state on close; if rollback fails or connection state is uncertain, evict the connection rather than reusing it. In Spring or Jakarta EE applications, let the framework's transaction manager handle commit/rollback instead of managing `Connection` manually in every repository method.

Key practices to keep:

- Validate inputs before opening a transaction whenever possible.
- Lock both accounts in deterministic order.
- Check exact row counts on every `UPDATE`/`INSERT`.
- Use `BigDecimal` for money.
- Never return success before committing.
- If any step fails, roll back the entire transaction.

## 9. Preventing Duplicate Transfer Requests via Idempotency

A real-world scenario: a client sends a transfer request, the server commits successfully, yet the network drops the response. Unsure whether the transfer succeeded, the client retries. Without idempotency, funds could be debited twice.

### 9.1. Unique request_id

`transfers_lab` already enforces:

~~~sql
request_id UUID NOT NULL UNIQUE
~~~

The application generates one UUID per logical operation and reuses that same UUID across retries of the same request.

### 9.2. Processing Flow

1. Receive `request_id`.
2. Look up any existing transfer for that `request_id`.
3. If found, return the stored result without running debit/credit again.
4. If not found, execute the transaction.
5. Insert the transfer with `request_id` inside the same transaction as debit, credit, and ledger writes.
6. If two concurrent requests share the same `request_id`, the `UNIQUE` constraint permits only one transaction to insert the record.
7. The conflicting transaction must roll back; afterward, read the committed result by `request_id` and return it to the caller.

### 9.3. Do Not Rely Solely on a Pre-Check SELECT

Two transactions can run concurrently:

~~~text
T1: SELECT request_id -> not found
T2: SELECT request_id -> not found
T1: execute debit/credit
T2: execute debit/credit
~~~

A preliminary `SELECT` alone cannot prevent a race condition. The `UNIQUE` constraint and transaction are the final line of defense. Application code must catch the unique violation and fetch the committed result.

### 9.4. Idempotency Keys Must Be Bound to the Payload

If a client reuses the same `request_id` with a different amount or account, never return the cached result without detecting the mismatch.

Store a hash or key request fields:

- `from_account_id`
- `to_account_id`
- `amount`
- `currency`
- client/request scope

When `request_id` already exists, compare payloads. If they differ, reject with a conflict error because the same idempotency key is being reused for a different request.

### 9.5. Storing Business Results

To return the exact same response on retries, the request/transfer table can store `transfer_id`, status, and required response fields. Ensure the idempotency record and balance mutations commit in the same transaction.

## 10. Handling Concurrency When Two Transactions Spend the Same Balance

Suppose account 1001 holds 300,000 VND. Two concurrent requests each attempt to transfer 200,000 VND.

If both read the balance before locking:

~~~text
T1 reads 300,000
T2 reads 300,000
T1 sees sufficient funds
T2 sees sufficient funds
T1 deducts 200,000
T2 deducts 200,000
~~~

If code writes back new balances computed from stale reads, lost updates or negative balances can occur depending on the implementation.

### 10.1. Atomic Conditional UPDATE

An essential safeguard:

~~~sql
UPDATE bank_accounts_lab
SET balance = balance - 200000.00
WHERE account_id = 1001
  AND balance >= 200000.00;
~~~

The database evaluates the predicate and performs the update atomically in one statement. Under contention, the second statement waits for the row lock and evaluates against the updated committed row; it cannot deduct if the remaining balance is insufficient. Checking `rowcount == 1` is mandatory.

### 10.2. SELECT FOR UPDATE

~~~sql
BEGIN;

SELECT account_id, balance
FROM bank_accounts_lab
WHERE account_id = 1001
FOR UPDATE;

-- Check balance after acquiring lock.
-- Debit, credit, ledger...

COMMIT;
~~~

`SELECT FOR UPDATE` holds a row lock until the transaction finishes. Concurrent requests attempting to update the same row must wait.

### 10.3. Combining Locks and Conditional UPDATEs

For critical transfer paths, combine all three layers:

- `SELECT FOR UPDATE` to read consistent state and validate multiple conditions.
- `UPDATE ... WHERE balance >= amount` so the non-negative balance invariant is guarded inside the update itself.
- `CHECK(balance >= 0)` so the database rejects negative balances even if another write path bypasses application logic.

Defense in depth reduces reliance on any single assumption.

### 10.4. Experimenting with Two Concurrent Transactions

In two PostgreSQL sessions:

Session A:

~~~sql
BEGIN;
SELECT balance
FROM bank_accounts_lab
WHERE account_id = 1001
FOR UPDATE;
-- Pause here to observe the lock.
~~~

Session B:

~~~sql
BEGIN;
UPDATE bank_accounts_lab
SET balance = balance - 200000
WHERE account_id = 1001
  AND balance >= 200000;
~~~

Session B blocks waiting for A's lock. Once A commits or rolls back, B proceeds and evaluates its `UPDATE` predicate against the resulting row state. Inspect B's affected row count afterward.

Run this experiment only in a lab database, and finish both sessions with `COMMIT`/`ROLLBACK`.

## 11. Isolation Levels and Lock Choices

The isolation level governs how transactions observe each other's changes and which anomalies can occur.

### 11.1. Read Committed

PostgreSQL defaults to `READ COMMITTED`. Each statement sees a fresh snapshot. A contending `UPDATE` waits for the row lock and re-evaluates its predicate on the latest committed row version under PostgreSQL's rules.

`READ COMMITTED` works well for many operations paired with conditional `UPDATE`s or `SELECT FOR UPDATE`, though it does not automatically protect complex multi-row invariants.

### 11.2. Repeatable Read

`REPEATABLE READ` holds a consistent snapshot across the entire transaction. In PostgreSQL, write conflicts raise a serialization-style error when a transaction tries to update a row modified after its snapshot began.

Applications must be prepared to roll back and retry the entire transaction in such cases.

### 11.3. Serializable

`SERIALIZABLE` enforces outcomes equivalent to some serial execution order. The DBMS may abort a transaction to prevent anomalies, so applications must catch serialization failures and retry.

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Read, check invariants, and write data.

COMMIT;
~~~

`SERIALIZABLE` is not the right default for every endpoint; it can increase contention and retries. Choose based on the invariants requiring protection, workload characteristics, and retry support.

### 11.4. Pessimistic vs. Optimistic Concurrency

**Pessimistic locking**: lock rows before modifying them, e.g. `SELECT FOR UPDATE`. Fits high-contention scenarios or short critical sections.

**Optimistic concurrency**: read a version column, then update only if the version is unchanged:

~~~sql
UPDATE bank_accounts_lab
SET balance = balance - 100,
    version = version + 1
WHERE account_id = 1001
  AND version = 7
  AND balance >= 100;
~~~

If the row count is 0, either the row changed or the condition failed. This requires a `version` column and conflict-handling logic. Note that `bank_accounts_lab` above does not include a `version` column; add one if testing this statement.

## 12. Deadlocks and Lock Acquisition Order

A deadlock occurs when:

~~~text
T1 locks account A, waits for account B
T2 locks account B, waits for account A
~~~

Neither transaction can proceed. The DBMS detects the cycle and aborts one transaction.

### 12.1. Consistent Ordering Rule

When locking multiple accounts:

~~~sql
SELECT account_id
FROM bank_accounts_lab
WHERE account_id IN (:id1, :id2)
ORDER BY account_id
FOR UPDATE;
~~~

All transfer flows must lock accounts in ascending `account_id` order. Across different entity types, define a global hierarchy—such as accounts before transfer metadata, or inventory ordered by ascending `product_id`.

### 12.2. Keep Transactions Short

Never:

- Call external APIs while holding locks.
- Wait for human user confirmation.
- Perform slow file I/O or heavy unrelated computation.
- Span a transaction across multiple HTTP requests.

Prepare inputs and run lock-independent computations before `BEGIN`; keep the database read/write section as brief as possible.

### 12.3. Retrying Deadlocks

On a deadlock:

1. The DBMS aborts the victim transaction.
2. The application rolls back and closes that transaction.
3. Wait with randomized jitter backoff.
4. Start a fresh transaction.
5. Re-execute the entire read, validation, and write flow.
6. Cap the maximum number of retries.

Never retry infinitely, and never re-run only the final failed statement.

## 13. Order Placement and Inventory Reservation in One Transaction

A transfer protects two balances; order placement coordinates the order header, line items, and inventory.

### 13.1. Product and Inventory Schema

~~~sql
CREATE TABLE products_lab (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE inventory_lab (
    product_id BIGINT PRIMARY KEY
        REFERENCES products_lab(product_id),
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0),
    reserved_quantity INTEGER NOT NULL DEFAULT 0
        CHECK (reserved_quantity >= 0)
);

CREATE TABLE orders_lab (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    currency CHAR(3) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (status IN (
        'PENDING_PAYMENT',
        'CONFIRMED',
        'CANCELLED',
        'PAYMENT_FAILED'
    ))
);

CREATE TABLE order_items_lab (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders_lab(order_id),
    product_id BIGINT NOT NULL REFERENCES products_lab(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(18, 2) NOT NULL CHECK (line_total >= 0)
);
~~~

Here inventory tracks two columns:

- `available_quantity`: stock still available for purchase/reservation.
- `reserved_quantity`: stock held for in-progress orders.

Other systems use `on_hand`, `allocated`, `available`, or stock movement ledgers. What matters is defining clear meanings and invariants.

### 13.2. Loading Sample Products

~~~sql
INSERT INTO products_lab(product_id, product_name)
VALUES
    (9001, 'Keyboard'),
    (9002, 'Mouse'),
    (9003, 'Monitor');

INSERT INTO inventory_lab(product_id, available_quantity, reserved_quantity)
VALUES
    (9001, 10, 0),
    (9002, 20, 0),
    (9003, 2, 0);
~~~

### 13.3. Sample Order Request

Customer 700 wants to order:

| Product | Quantity | Server-Side Unit Price |
|---|---:|---:|
| Keyboard | 1 | 800,000 |
| Mouse | 2 | 250,000 |

Subtotal before shipping/tax is 1,300,000. Never trust client-submitted prices; the server must look up valid prices from the catalog or a verified price snapshot.

### 13.4. Order Creation and Stock Reservation Transaction

Flow:

1. Validate non-empty cart, positive quantities, and no unmerged duplicate products.
2. Compute total from server-side prices.
3. Begin transaction.
4. Lock inventory rows in ascending `product_id` order.
5. Verify sufficient stock and active products.
6. Create order in `PENDING_PAYMENT` status.
7. For each SKU, shift quantity from `available` to `reserved` via conditional `UPDATE`.
8. Verify every `UPDATE` affects exactly one row.
9. Insert `order_items` with `unit_price` snapshot and `line_total`.
10. Write an outbox event to initiate payment after commit.
11. Commit.

Core SQL example:

~~~sql
BEGIN;

-- Lock inventory in product_id order to reduce deadlocks.
SELECT product_id, available_quantity
FROM inventory_lab
WHERE product_id IN (9001, 9002)
ORDER BY product_id
FOR UPDATE;

-- Application verifies both products and quantities are available:
-- product 9001 needs 1, product 9002 needs 2.

INSERT INTO orders_lab (
    request_id, customer_id, status, currency, total_amount
)
VALUES (
    '22222222-2222-4222-8222-222222222222',
    700,
    'PENDING_PAYMENT',
    'VND',
    1300000.00
)
RETURNING order_id;

-- Assume the application receives order_id = 501.
UPDATE inventory_lab
SET available_quantity = available_quantity - 1,
    reserved_quantity = reserved_quantity + 1
WHERE product_id = 9001
  AND available_quantity >= 1;

UPDATE inventory_lab
SET available_quantity = available_quantity - 2,
    reserved_quantity = reserved_quantity + 2
WHERE product_id = 9002
  AND available_quantity >= 2;

INSERT INTO order_items_lab
    (order_id, product_id, quantity, unit_price, line_total)
VALUES
    (501, 9001, 1, 800000.00, 800000.00),
    (501, 9002, 2, 250000.00, 500000.00);

COMMIT;
~~~

This illustrates the SQL sequence; production code must verify the row count of every `UPDATE`. If the second product lacks stock, rolling back removes the order, lines, and the reservation on the first product.

### 13.5. Why Lock Inventory in Deterministic Order?

Two orders can contain the same two products in opposite cart order. If one transaction locks 9001 before 9002 while the other locks 9002 before 9001, they can deadlock. Standardizing on ascending `product_id` order prevents opposite lock ordering.

### 13.6. Merge Duplicate SKUs Before Updating

If a cart contains:

| Line | Product | Quantity |
|---|---|---:|
| 1 | 9002 | 1 |
| 2 | 9002 | 2 |

Merge them into product 9002 quantity 3 before locking and updating inventory, or apply equivalent aggregation logic. Processing raw unmerged lines leads to inconsistent stock checks and confusing repeated updates.

### 13.7. Stock and Prices Must Be Verified Server-Side

Never trust:

- That a `product_id` in the cart is still active for sale.
- A client-supplied `unit_price`.
- A client-supplied `total_amount`.
- A previously fetched `available_quantity` still being valid.

The database must validate stock at write time. Prices must come from an authoritative source and be snapshotted into `order_items` so order history does not mutate when catalog prices change.

## 14. External Payments: Database Transactions Do Not Span Payment Gateways

A PostgreSQL transaction cannot automatically roll back funds already captured by an external payment gateway. This is a hard boundary.

### 14.1. Never Call a Payment Gateway Inside a Lock-Holding Transaction

Bad flow:

~~~text
BEGIN
  lock inventory
  create order
  call payment gateway over network
  wait 20 seconds
  gateway timeout
ROLLBACK
~~~

The gateway may have captured payment before the response timed out. Rolling back the database does not refund the gateway charge, and holding locks across network waits causes severe contention.

### 14.2. State-Machine Pattern

A common resilient flow:

~~~text
NEW REQUEST
    |
    v
DB TRANSACTION
  create order PENDING_PAYMENT
  reserve inventory
  create payment intent record
  insert outbox event
COMMIT
    |
    v
OUTBOX WORKER
  call payment provider with idempotency key
    |
    +---- success ----> mark payment PAID, order CONFIRMED
    |
    +---- failure ----> mark payment FAILED, release inventory
    |
    +---- unknown ----> reconcile/query provider before retry
~~~

Each database state update must also run inside its own transaction. For example, upon payment success, update payment state, order state, and any internal notification outbox record in one transaction.

### 14.3. Transactional Outbox

The outbox records outgoing events in the same transaction that creates the order:

~~~sql
CREATE TABLE outbox_events_lab (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

Inside the order-creation transaction:

~~~sql
INSERT INTO outbox_events_lab (
    aggregate_type, aggregate_id, event_type, payload
)
VALUES (
    'ORDER',
    501,
    'PAYMENT_REQUESTED',
    '{"orderId":501,"amount":"1300000.00","currency":"VND"}'::jsonb
);
~~~

If the transaction rolls back, the outbox event rolls back too. If it commits, the worker reads and dispatches the event, marking `published_at` safely once dispatched.

Outbox patterns typically deliver at-least-once semantics, not guaranteed exactly-once delivery. Consumers need idempotency/deduplication keyed on `event_id` or business keys.

### 14.4. Sagas and Compensation

When workflows span multiple independent systems, no single ACID transaction covers everything. Use a Saga:

- Step to reserve inventory.
- Step to create payment intent / charge payment.
- Step to confirm the order.
- If a later step fails, run compensating actions such as releasing stock or issuing a refund.

A compensating action is not a physical rollback of the earlier transaction. It is a brand-new business operation that can itself fail and requires its own retries and reconciliation.

## 15. Idempotent Order Placement

Clients may retry order-creation requests after timeouts. If each retry creates a new order, customers can end up with double stock reservations or double charges.

### 15.1. Unique request_id

`orders_lab` enforces:

~~~sql
request_id UUID NOT NULL UNIQUE
~~~

A single logical request must retain the exact same `request_id` across retries.

### 15.2. Payload Hash

Store a hash or snapshot of core request fields. If the same `request_id` arrives with a different customer, SKU, quantity, or currency, reject it rather than mistakenly returning the earlier order.

### 15.3. Concurrency Handling

Two workers processing the same new `request_id` simultaneously can both start. The `UNIQUE` constraint guards the final write. The losing transaction rolls back its inventory reservation and reads the order created by the winning transaction.

### 15.4. Idempotency at the Payment Provider

If the outbox worker times out calling the provider, reuse the same provider idempotency key or query the payment intent status before retrying. Never mint a fresh payment intent on every retry without checking the previous attempt.

## 16. ROLLBACK and Mid-Transaction Failures

A transaction must handle failures cleanly at any point.

### 16.1. Money Transfer: Failure After Debit

Suppose:

1. Source debit succeeds.
2. Destination credit fails because the account is closed or invalid.
3. Transaction rolls back.

Expected state:

- Source balance reverts to its pre-transaction value.
- Destination balance stays unchanged.
- No transfer record exists.
- No ledger entries exist.

Never issue an external “compensating credit” outside the transaction to fix an uncommitted failure. Before commit, `ROLLBACK` is the proper way to undo all uncommitted changes.

### 16.2. Order Placement: Later Item Out of Stock

Suppose:

- Product A has 5 in stock; customer orders 2.
- Product B has 1 in stock; customer orders 3.

Even if A was reserved before discovering B is short, rolling back restores A's original counts and leaves no partial order behind.

### 16.3. COMMIT Can Fail or Lose Its Response

If the server committed yet the connection dropped before the client received the response, the client does not know the outcome. This is where the idempotency key shines:

1. Keep the `request_id`.
2. Reconnect.
3. Look up the transfer/order by `request_id`.
4. If already completed or in progress, return that outcome.
5. Re-run only if confirmed uncommitted and permitted by workflow rules.

Never assume an error during `COMMIT` guarantees the transaction rolled back.

## 17. SAVEPOINT When Only an Optional Part Can Be Skipped

A savepoint marks a point inside a transaction to roll back only a portion of changes.

Example:

~~~sql
BEGIN;

INSERT INTO orders_lab (
    request_id, customer_id, status, currency, total_amount
)
VALUES (
    '33333333-3333-4333-8333-333333333333',
    700, 'PENDING_PAYMENT', 'VND', 100000.00
);

SAVEPOINT optional_discount;

-- An optional promotional step that might fail.
-- If it fails, roll back to the savepoint:
ROLLBACK TO SAVEPOINT optional_discount;

-- Continue mandatory business steps.
COMMIT;
~~~

Savepoints do not replace the main transaction. Use them only when the business explicitly designates a step as optional. Never partially roll back and commit if a mandatory invariant was broken.

## 18. Transactions in Java JDBC

JDBC defaults to auto-commit. To group multiple statements in one transaction, disable auto-commit.

### 18.1. Basic Pattern

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        debit(connection, fromId, amount);
        credit(connection, toId, amount);
        insertTransfer(connection, requestId, fromId, toId, amount);

        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    }
}
~~~

### 18.2. Why Not Use a Different Connection per Statement?

A transaction belongs to one database session/connection. If debit runs on connection A and credit runs on connection B, they are not in the same transaction. Committing or rolling back A has zero effect on B.

Keep the same `Connection` throughout the entire operation.

### 18.3. Auto-Commit and Connection Pools

With connection pooling:

- Connections are reused across requests.
- Every transaction must be explicitly committed or rolled back.
- Do not return a connection with unexpected auto-commit, isolation, or read-only flags to the pool.
- Frameworks/pools typically reset state; avoid mutating connection state outside pool contracts.

When managing raw JDBC manually, restore state cleanly or discard connections whose state is uncertain.

### 18.4. Spring Transactions

In Spring applications, use the transaction manager:

~~~java
@Transactional
public TransferResult transfer(TransferCommand command) {
    accountRepository.debit(
        command.fromId(),
        command.amount()
    );
    accountRepository.credit(
        command.toId(),
        command.amount()
    );
    return transferRepository.insert(command);
}
~~~

The transaction manager binds repository calls to the same transaction. Keep in mind:

- All repositories must share the same transaction manager / `DataSource`.
- Default rollback applies to unchecked exceptions; configure `rollbackFor` if checked exceptions should roll back too.
- Never swallow exceptions and return success.
- Self-invocation within the same bean may bypass the transaction proxy depending on configuration.
- Never call slow remote services inside `@Transactional`.

Read your framework documentation and configuration carefully; annotations do not magically turn separate databases into a single distributed transaction.

## 19. Transactions in Python DB-API

DB-API drivers manage transactions and commit/rollback on the connection object. Exact context manager semantics vary by driver.

General pattern:

~~~python
connection.autocommit = False

try:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE bank_accounts_lab
            SET balance = balance - %s
            WHERE account_id = %s
              AND balance >= %s
            """,
            (amount, from_id, amount),
        )
        if cursor.rowcount != 1:
            raise ValueError("Insufficient funds or invalid source")

        cursor.execute(
            """
            UPDATE bank_accounts_lab
            SET balance = balance + %s
            WHERE account_id = %s
            """,
            (amount, to_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Invalid destination")

    connection.commit()
except Exception:
    connection.rollback()
    raise
~~~

This example uses psycopg `%s` placeholders; do not copy `%s` verbatim to `sqlite3`, which uses `?`. Check `autocommit`, context manager behavior, and `rowcount` semantics for your specific driver.

## 20. Stored Procedures and Transaction Ownership

Transactions can be controlled at the application layer or inside stored procedures, yet ownership of the transaction boundary must be unambiguous.

### 20.1. Application-Owned Transactions

The application opens the transaction, invokes procedures/statements within it, and commits or rolls back at the end. This is standard in service/repository architectures.

### 20.2. Procedure-Owned Transactions

Some DBMSs allow procedures to manage transactions within specific limits. This works when business logic lives entirely inside the database, though semantics vary across DBMSs.

Do not write a procedure that calls `COMMIT`/`ROLLBACK` internally while also being invoked inside an application-managed transaction without understanding DBMS rules. PostgreSQL functions and procedures also differ in transaction-control support; transaction statements are not permitted in every call context.

### 20.3. Avoid Ambiguous Mixed Boundaries

Pick one clear owner:

- Application transaction manager; or
- Stored procedure explicitly designed to own transactions under your DBMS.

Document the contract for callers: whether the procedure commits on its own, whether it can run inside an outer transaction, which errors are raised, and the resulting state on failure.

## 21. Testing Money Transfer Transactions

Tests must verify both final state and atomicity.

### 21.1. Success Test

Fixture:

- Account A: 1,000,000 VND.
- Account B: 300,000 VND.
- Transfer 200,000 VND.

Assertions:

- A has 800,000.
- B has 500,000.
- One transfer record exists.
- Two ledger entries exist.
- Total debits equal total credits.
- `request_id` appears once.

### 21.2. Insufficient Funds Test

Transfer 2,000,000 from A holding 1,000,000:

- Debit row count = 0.
- Transaction rolls back.
- Balances of A and B stay unchanged.
- Zero transfer records.
- Zero ledger entries.

### 21.3. Invalid Destination Account Test

Debit executes first, then credit fails to find the destination account:

- Rollback.
- Source balance reverts to original amount.
- Zero transfer/ledger records.

### 21.4. Same-Account Test

Transferring from account 1001 to 1001 must be rejected before writing. Constraint `from_account_id <> to_account_id` acts as an additional database guard.

### 21.5. Currency Mismatch Test

Disallow direct transfers between VND and USD without a defined FX workflow. Never add/subtract numbers across differing currencies as though they balance.

### 21.6. Duplicate Request Test

Submit the same `request_id` twice:

- Only one transfer is created.
- Debit/credit applies once.
- The second call returns the stored outcome or conflict per contract.
- If the payload differs, reject key reuse.

### 21.7. Concurrency Test

Account holds 300,000; launch two concurrent 200,000 transfers:

- At most one succeeds.
- The other fails due to insufficient funds or retries/re-reads and fails.
- Final balance is non-negative.
- Ledger and transfer records match the single successful transfer.

## 22. Testing Order Placement Transactions

### 22.1. Sufficient Stock Test

Order Keyboard ×1 and Mouse ×2:

- Order is created.
- Two `order_items` are created.
- Keyboard `available` decreases by 1.
- Keyboard `reserved` increases by 1.
- Mouse `available` decreases by 2.
- Mouse `reserved` increases by 2.
- Order `total_amount` equals sum of `line_total`.
- One `PAYMENT_REQUESTED` outbox event exists.

### 22.2. Out-of-Stock on Later Item Test

Keyboard has 10; Monitor has 2; request asks for Keyboard ×1 and Monitor ×3:

- No order is committed.
- No `order_items` are committed.
- Keyboard still has 10.
- Monitor still has 2.
- No outbox event exists.

This is a critical test proving full rollback.

### 22.3. Empty Request and Invalid Quantity Tests

- Empty cart: reject before transaction or roll back.
- Zero/negative quantity: rejected by validation/constraints.
- Nonexistent product: rejected by FK or validation.
- Inactive product: do not reserve stock.
- Duplicate SKU: merge or handle by explicit rule.

### 22.4. Two Orders Competing for the Last Unit

Inventory has 1 unit left. Two concurrent requests each order 1:

- Only one request reserves successfully.
- The other does not commit a stock-reserved order.
- `available` stays non-negative.
- `reserved` increases by exactly 1.

### 22.5. Failure After Commit Before Dispatching Event

If the application crashes after committing the order yet before notifying the payment worker, the outbox event remains safely in the database. The worker picks it up upon recovery. This is why outbox rows are written in the same transaction as the order.

## 23. Testing via Transaction Rollback for Fixture Isolation

Some integration tests run inside a transaction and roll back after assertions:

~~~text
BEGIN test transaction
  insert fixtures
  execute business operation
  assert database state
ROLLBACK
~~~

This keeps the database clean, though watch out for caveats:

- Multi-connection tests cannot see uncommitted fixtures.
- Async workers cannot process uncommitted outbox events.
- Concurrency tests require genuinely separate connections/transactions, not one outer wrapper transaction.
- Some test frameworks open their own test transaction; explicit commits in production code interact with test transactions in framework-specific ways.

For outbox/worker or concurrency tests, use a dedicated test schema/database with explicit cleanup instead of relying on a single rollback wrapper.

## 24. Invariants to Verify After Transactions

### 24.1. Zero-Fee Money Transfers

For two same-currency accounts:

~~~text
source_balance_before + destination_balance_before
=
source_balance_after + destination_balance_after
~~~

If fees apply, include the fee account in the equation.

Ledger:

~~~text
SUM(DEBIT amount) = SUM(CREDIT amount)
~~~

per transfer under the simple two-entry model.

### 24.2. Order Placement

~~~text
order.total_amount
= SUM(order_items.line_total)
  + shipping_fee
  + tax
  - discount
~~~

Depending on the inventory model:

~~~text
available_quantity >= 0
reserved_quantity >= 0
~~~

Upon successful reservation:

~~~text
available_before - available_after
= quantity_reserved

reserved_after - reserved_before
= quantity_reserved
~~~

When confirming/fulfilling an order, transitions from `reserved` to `sold` must be consistent. When canceling, release reservations exactly once.

## 25. State Machines for Orders and Payments

Transactions persist valid state changes atomically, while a state machine defines **which state transitions are permitted**.

Order example:

~~~text
PENDING_PAYMENT
   | payment success
   v
CONFIRMED

PENDING_PAYMENT
   | payment failure/expiry
   v
PAYMENT_FAILED or CANCELLED
~~~

Never allow an already `CANCELLED` order to flip to `CONFIRMED` because a worker processed a late event. Use conditional status predicates during updates:

~~~sql
UPDATE orders_lab
SET status = 'CONFIRMED'
WHERE order_id = 501
  AND status = 'PENDING_PAYMENT';
~~~

Check row count:

- 1: state transition succeeded.
- 0: state already changed or order missing; re-read and handle idempotently.

When canceling an order and releasing stock, also ensure reservations release at most once. Use conditional state transitions paired with unique stock movement/action records per order/item.

## 26. Common Mistakes

### Mistake 1 — Using a Separate Connection per Statement

Debit and credit on two connections are not in the same transaction. Reuse one connection or transaction manager across all related changes.

### Mistake 2 — Forgetting to Disable Auto-Commit

In JDBC, auto-commit commits every statement immediately. Disable auto-commit or use a transaction manager.

### Mistake 3 — Committing Before Writing All Ledger/Order Items

Early commits leave half-written data. Define full transaction boundaries before coding.

### Mistake 4 — Ignoring Affected Row Counts

An `UPDATE` affecting 0 rows can indicate insufficient funds, missing accounts, or a changed status. Never proceed with dependent steps.

### Mistake 5 — Reading Balance Then Updating with Old Value

Two concurrent requests can double-spend the balance. Use row locks or atomic conditional `UPDATE`s plus constraints.

### Mistake 6 — Not Locking in a Consistent Order

Two transactions acquiring locks in opposite order can deadlock. Sort lock targets by a stable key.

### Mistake 7 — Assuming CHECK Constraints Replace Transactions

`CHECK(balance >= 0)` stops negative balances, yet does not ensure debit, credit, and ledger writes occur atomically. Transactions are still required.

### Mistake 8 — Using FLOAT for Money

Binary floating-point errors cause totals to drift. Use `NUMERIC`/`DECIMAL` and `BigDecimal`/`Decimal` in application code.

### Mistake 9 — Trusting Client-Submitted Prices and Totals

Clients can tamper with requests. Compute prices server-side and snapshot them onto order items.

### Mistake 10 — Holding Transactions Open Across Payment Gateway Calls

Long network calls hold locks and cannot roll back external side effects. Use outboxes and state machines.

### Mistake 11 — Thinking Database Rollback Refunds External Payments

Rollbacks affect only that database transaction. Gateway refunds require separate compensating API calls.

### Mistake 12 — Retrying Every Error

Syntax errors, invalid inputs, permission errors, and constraint violations do not self-heal. Blind retries amplify load.

### Mistake 13 — Retrying Only the Last Statement After a Deadlock

The victim transaction has already rolled back. Start a brand-new transaction and replay the entire unit of work.

### Mistake 14 — Missing Idempotency Keys

Client retries after timeouts can create duplicate transfers or orders. Enforce `UNIQUE` request IDs and persist outcomes in the same transaction.

### Mistake 15 — Checking Idempotency Only via SELECT

Two transactions can both observe the key missing. Only a `UNIQUE` constraint resolves the race; catch the conflict and read the committed outcome.

### Mistake 16 — Same Idempotency Key with Different Payload

Can return a misleading old response or mask modified requests. Persist and compare payload hashes/fields.

### Mistake 17 — Updating Inventory per Line Without Merging Duplicate SKUs

Duplicate SKUs in a cart cause repeated checks and updates. Aggregate quantities by product before reserving stock.

### Mistake 18 — Joining Two One-to-Many Child Tables Directly Before Summing

1:N joins on both sides multiply rows. Pre-aggregate each side before joining.

### Mistake 19 — Sending Emails Before Commit

The transaction might roll back after the email is already sent. Write to an outbox inside the transaction and dispatch after commit.

### Mistake 20 — Swallowing Exceptions

Catching without rethrowing tricks transaction managers into committing partial work. Handle only intentional cases; propagate failures.

### Mistake 21 — Mishandling Rollback Errors

Rollback itself can fail if the connection dropped. Attach rollback exceptions as suppressed/cause and evict unhealthy connections from the pool.

### Mistake 22 — Assuming COMMIT Timeout Means Rollback

Commit status is ambiguous if the response is lost. Look up by idempotency key before retrying.

### Mistake 23 — Overly Long Transactions

Holding locks across network calls or heavy computation fuels contention and deadlocks. Keep transactions short.

### Mistake 24 — Never Testing Concurrent Requests

Sequential tests miss race conditions. Write multi-connection integration tests with synchronized timing.

### Mistake 25 — Releasing Inventory Twice on Cancellation

Two cancel workers could both increment `available_quantity`. Use conditional state transitions and unique stock movement records.

## 27. Workflow for Implementing a Business Transaction

Before coding:

1. Write down business invariants clearly.
2. Identify every table modified.
3. Identify which steps must be atomic.
4. Pick constraints that enforce invariants at the database level.
5. Identify rows requiring locks and their lock acquisition order.
6. Pick an isolation level matching the anomalies to prevent.
7. Design idempotency keys and retry behavior.
8. Identify external side effects and outbox/compensation flows.

During execution:

1. Validate inputs that do not require the database.
2. Start the transaction.
3. Read/lock required rows.
4. Verify business preconditions.
5. Apply each mutation and check affected row counts.
6. Write ledger/outbox/idempotency rows in the same transaction as needed.
7. Commit.
8. Return success only after commit is confirmed.
9. On error, roll back; classify the error and retry only when safe.

Post-execution:

- Log correlation/request IDs, operation names, and commit status.
- Never log credentials or unnecessary sensitive data.
- Monitor deadlocks, lock wait times, retry rates, transaction duration, and outbox lag.
- Periodically reconcile ledgers/balances and orders/reservations.

## 28. Practice Exercises with Answers

### Exercise 1 — Defining Transaction Boundaries

A transfer involves debit, credit, and inserting a transfer row. Should you commit right after the debit?

**Answer:** No. All three mutations must belong to the same transaction.

### Exercise 2 — Negative Balances

Which constraint prevents negative balances?

~~~sql
CHECK (balance >= 0)
~~~

**Answer:** A `CHECK` constraint on `balance`. It acts as a safety net alongside proper debit logic.

### Exercise 3 — Valid Transfer Amounts

Can zero or negative amounts be transferred?

**Answer:** Not in this model; validate in the application and enforce `CHECK(amount > 0)`.

### Exercise 4 — Currencies

Can you add 100,000 VND to a USD account without FX?

**Answer:** No. Accounts must match currency or go through an explicit FX/pricing workflow.

### Exercise 5 — Debit Row Count Equals 0

What should the application do?

**Answer:** Do not credit; roll back and return an appropriate business error such as insufficient funds or invalid account.

### Exercise 6 — Credit Fails After Debit

What is the expected outcome?

**Answer:** Roll back the entire transaction so source balance reverts to its initial state with zero transfer/ledger rows saved.

### Exercise 7 — Why Use NUMERIC?

**Answer:** `NUMERIC`/`DECIMAL` stores exact decimal digits with defined precision/scale; `FLOAT` introduces binary representation errors.

### Exercise 8 — FOR UPDATE

What is the purpose of `SELECT ... FOR UPDATE`?

**Answer:** Locks selected rows so concurrent transactions cannot modify them until the holding transaction ends.

### Exercise 9 — Lock Order

In what order should two opposite-direction transfers acquire locks?

**Answer:** The same deterministic order, such as ascending `account_id`.

### Exercise 10 — Conditional UPDATE

Why include `WHERE balance >= amount`?

**Answer:** Tests the condition and deducts funds atomically in one statement, preventing spending a balance altered by another transaction.

### Exercise 11 — Idempotency

A client times out after the server commits and retries the same request. What prevents transferring twice?

**Answer:** A `UNIQUE` constraint on `request_id`, written inside the same transaction, allowing retries to return the committed result.

### Exercise 12 — Same Key, Different Payload

A client reuses `request_id` with a different amount. How do you handle it?

**Answer:** Compare against the stored payload and reject with a conflict; never execute a new request under an old key.

### Exercise 13 — Deadlocks

After a deadlock, is re-running only the final `UPDATE` correct?

**Answer:** No. Roll back and replay the entire transaction from the start.

### Exercise 14 — Serializable

Can `SERIALIZABLE` produce serialization failures?

**Answer:** Yes. Applications must roll back and retry the full transaction with a retry cap.

### Exercise 15 — Order Missing the Second Item

The first item was reserved, then the second item is out of stock. What is the state after rollback?

**Answer:** Zero committed orders or `order_items`; the reservation on the first item is undone.

### Exercise 16 — Cart with Duplicate SKUs

Two cart lines reference the same product with quantities 1 and 2. What should you do?

**Answer:** Merge into quantity 3 (or equivalent aggregation) before checking and reserving stock.

### Exercise 17 — Client-Supplied Prices

Should you trust `unit_price` sent by the client?

**Answer:** No. Fetch prices server-side and snapshot them into `order_items`.

### Exercise 18 — Payment Gateway Timeout

Does a database rollback prove the gateway did not charge the customer?

**Answer:** No. The external outcome is uncertain; query the payment intent or use provider idempotency keys.

### Exercise 19 — Outbox

Why write outbox events inside the order-creation transaction?

**Answer:** If the order commits, the event is persisted too; if it rolls back, the event rolls back, preventing lost events between DB commit and message publish.

### Exercise 20 — Duplicate Outbox Delivery

Can a worker dispatch the same event twice?

**Answer:** Yes under at-least-once delivery. Consumers must deduplicate / be idempotent.

### Exercise 21 — Savepoints

What are savepoints used for?

**Answer:** Rolling back part of a transaction to a named marker when business rules permit continuing the rest of the transaction.

### Exercise 22 — JDBC Connections

Are a debit on connection A and a credit on connection B in the same transaction?

**Answer:** No. Transactions are bound to a single session/connection; reuse one connection or a transaction manager.

### Exercise 23 — Auto-Commit

Why disable auto-commit in multi-statement JDBC transactions?

**Answer:** To stop each statement from committing individually before the full unit of work completes.

### Exercise 24 — Concurrency Testing

An account holds 300,000; two requests transfer 200,000 concurrently. What is the right result?

**Answer:** At most one transfer succeeds; balance stays non-negative and the ledger records only the single successful transfer.

### Exercise 25 — Double Inventory Release

Two workers try to cancel the same order simultaneously. How do you avoid restoring stock twice?

**Answer:** Conditional state transition from cancelable statuses paired with unique stock movement/reservation action records.

### Exercise 26 — Lost Commit Response

Should you resubmit an order creation with a brand-new `request_id`?

**Answer:** No. Query or retry using the exact same idempotency key first; a new key could create a second order.

### Exercise 27 — Transaction Duration

Should you wait for user confirmation while holding `FOR UPDATE`?

**Answer:** No. Keep transactions short; never hold locks across user think time or network calls.

### Exercise 28 — Ledger Totals

In a zero-fee transfer, how must total debits and credits compare?

**Answer:** Equal within the same currency and transfer.

### Exercise 29 — Isolation Levels

Does `SERIALIZABLE` mean applications no longer need concurrency error handling?

**Answer:** No. The DBMS can abort transactions to preserve serializability; applications must implement proper retries.

### Exercise 30 — Testing Rollbacks

List three assertions when a failure happens after a successful debit.

**Answer:** Source and destination balances equal their pre-transaction values; zero transfer records exist; zero ledger entries exist.

## 29. Quick Reference Table

| Component | Role |
|---|---|
| `BEGIN` | Starts a transaction |
| `COMMIT` | Confirms all changes within the transaction |
| `ROLLBACK` | Undoes all uncommitted changes |
| `SAVEPOINT` | Marks a point for partial rollback |
| `SELECT FOR UPDATE` | Locks rows to coordinate concurrent writes |
| Conditional `UPDATE` | Checks condition and updates in one atomic statement |
| `CHECK` | Enforces row-level invariants |
| `UNIQUE` | Prevents duplicate keys |
| `FOREIGN KEY` | Protects referential relationships |
| Row count | Verifies how many rows were actually modified |
| Idempotency key | Prevents duplicate execution of the same logical request |
| Deadlock retry | Rolls back and replays the full transaction up to a cap |
| Outbox | Persists events in the same transaction, dispatches after commit |
| Saga | Coordinates multi-system workflows with compensating actions |
| `Decimal`/`NUMERIC` | Stores money accurately at defined precision/scale |
| Stable lock order | Reduces deadlocks when locking multiple rows |

## Conclusion

**Money transfers and order placements are multi-step operations that must be protected by clear transaction boundaries.** Transactions guarantee related database mutations commit or roll back together, yet applications must still verify invariants, affected row counts, permissions, and final state.

When implementing:

- **Money transfers:** debit, credit, transfer record, and ledger entries belong in one transaction; use `NUMERIC`/`DECIMAL`, verify balances, and lock accounts in consistent order.
- **Order placement:** order header, inventory reservation, order items, and outbox rows belong in one transaction; validate every SKU and merge duplicate quantities.
- **Concurrency:** combine conditional `UPDATE`s, row locks, constraints, and suitable isolation levels; retry full transactions on transient concurrency errors.
- **Duplicate requests:** enforce `UNIQUE` idempotency keys, validate payloads, and store outcomes in the same transaction.
- **External systems:** never assume database rollbacks undo payments or emails; use outboxes, state machines, idempotency, and compensating actions.
- **Testing:** test happy paths, mid-flow failures, rollbacks, duplicate requests, and concurrent competing transactions.

A solid transaction is more than statements wrapped between `BEGIN` and `COMMIT`. It is a disciplined workflow with clear invariants, deterministic lock ordering, checked update conditions, failure recovery, and post-commit verifiability.
