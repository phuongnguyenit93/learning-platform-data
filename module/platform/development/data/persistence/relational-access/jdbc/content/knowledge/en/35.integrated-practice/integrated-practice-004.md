# Transferring Money Between Two Accounts in a Single Transaction with JDBC

In a Java application using **JDBC**, “transfer 125.50 currency units from account A to account B” sounds like just two `UPDATE` statements: subtract from A's balance, then add to B's balance. Yet if the first statement succeeds and the second fails, the system can **lose money**. If two requests transfer from A concurrently, both might read the stale balance and corrupt the total. If the server executes `COMMIT` but the connection drops before the application receives confirmation, retrying the request could **transfer the money twice**.

The lesson **“Transferring Money Between Two Accounts in a Single Transaction”** belongs to the **Integrated Practice** chapter of the **JDBC** module. We will combine `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, parameterized SQL, affected-row checks, `BigDecimal`, transactions, locking, exceptions, connection pools, and integration testing to build an atomic money-transfer example.

This lesson does not aim to build a complete production banking system. Real financial systems typically require an **immutable double-entry ledger**, authorization, command verification, reconciliation, idempotency, auditing, and stricter operational controls. Here we focus on the core invariant: **both balance changes and the transfer log entry must commit together or roll back together**.

**Expected outcome:** you can explain why both SQL statements require the same `Connection` and transaction, implement both the success and failure paths, test concurrency between transactions, and recognize the risks when a connection drops during commit.

## 1. Business problem and invariants to preserve

Suppose there are two accounts in the same currency:

```text
Before transfer
  A: 1,000.00 USD
  B:   300.00 USD
  Total: 1,300.00 USD

Transfer A → B: 125.50 USD

After successful transfer
  A:   874.50 USD
  B:   425.50 USD
  Total: 1,300.00 USD
```

A valid request must uphold the following invariants:

| Invariant | Description | How it is enforced |
| --- | --- | --- |
| **Atomicity** | Never debit A without crediting B | Both `UPDATE`s and transfer log inside **one transaction** |
| **Non-negative balance** | A is debited only with sufficient funds | `UPDATE ... WHERE balance >= ?`, DB `CHECK`, affected-row check |
| **Sum conservation** | With no fees or FX, `A + B` stays constant | Debit and credit the **exact same `BigDecimal`** |
| **Matching currency** | Never credit USD into a VND account | Validate both account currencies; never implicitly convert |
| **Both accounts exist and differ** | Never transfer to a missing account or to oneself | Validation and locked-row checks |
| **Each logical request executes at most once** | Resent requests do not double-transfer | Dedicated idempotency key with `UNIQUE`/primary key constraint |
| **Correctness under concurrency** | Two requests cannot spend the same old balance | Row locking and atomic `WHERE` predicate; two-connection tests |
| **Auditability** | Know what a committed transfer consisted of | Transfer record inserted in the same transaction, never post-commit |

**Do not confuse “one transaction” with “one SQL statement.”** JDBC allows multiple SQL statements to execute in the same transaction on one `Connection`. Writing atomically does not require concatenating everything into one huge SQL string or calling a stored procedure.

To avoid ambiguity, this example handles only **same-currency transfers with no fees and no FX conversion**, using two decimal places. Systems supporting VND (often modeled without two decimal places in business rules) or multiple currencies must define precision/scale and rounding rules **per currency** rather than hardcoding this example's contract.

## 2. Minimal schema design and seed data

We need an accounts table and a table recording executed commands. Illustrative schema:

```sql
CREATE TABLE accounts (
    id          BIGINT PRIMARY KEY,
    currency    CHAR(3) NOT NULL,
    balance     DECIMAL(19, 2) NOT NULL,
    version     BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT chk_account_balance_nonnegative
        CHECK (balance >= 0)
);

CREATE TABLE transfer_log (
    request_key         VARCHAR(64) PRIMARY KEY,
    source_account_id   BIGINT NOT NULL,
    target_account_id   BIGINT NOT NULL,
    currency            CHAR(3) NOT NULL,
    amount              DECIMAL(19, 2) NOT NULL,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_transfer_source
        FOREIGN KEY (source_account_id) REFERENCES accounts(id),
    CONSTRAINT fk_transfer_target
        FOREIGN KEY (target_account_id) REFERENCES accounts(id),
    CONSTRAINT chk_transfer_positive CHECK (amount > 0),
    CONSTRAINT chk_transfer_distinct
        CHECK (source_account_id <> target_account_id)
);
```

**Portability note:** this is illustrative DDL close to standard SQL. `CHECK` syntax, `DEFAULT`, timestamp types, transaction semantics, and constraint behavior can vary across DBMSs or storage engines. Use migrations tested against your deployed database. In some environments, `CHAR(3)` has specific blank-padding or collation rules; currency-mapping tests must verify this explicitly.

Seed data:

```sql
INSERT INTO accounts (id, currency, balance, version)
VALUES (101, 'USD', 1000.00, 0);

INSERT INTO accounts (id, currency, balance, version)
VALUES (202, 'USD', 300.00, 0);
```

Use a **dedicated test database** to run examples and modify data. Never run directly against real accounts or production systems.

### Why two tables?

- `accounts` holds the **current balance state** for querying and checking available funds.
- `transfer_log` stores **each committed transfer** along with a unique `request_key`, enabling reconciliation and duplicate-request detection.
- The `transfer_log` row is inserted **in the same transaction** as both balance updates; on rollback, all three changes disappear.
- `version` increments on balance updates so other systems can apply optimistic locking if needed; it does not replace this example's locking or transaction.
- The primary key `request_key` prevents **two transfer records with the same request key** at the database level. However, handling duplicate keys and indeterminate commit outcomes requires separate design; a constraint alone does not make an API completely idempotent.

### Assumptions you must not overlook

This example requires tables using a **true transactional engine**. If the storage engine does not support commit/rollback for these tables, `connection.rollback()` will not guarantee atomicity. All participating accounts must reside in the same database/resource managed by a single local JDBC transaction; if A and B live in two separate databases, a single `Connection` cannot guarantee atomicity across both.

## 3. Wrong approach: each UPDATE auto-commits independently

A tempting yet dangerous pattern:

```java
// WRONG PATTERN: each DAO borrows a connection and auto-commits.
try (Connection c = dataSource.getConnection();
     PreparedStatement s = c.prepareStatement(
             "UPDATE accounts SET balance = balance - ? WHERE id = ?")) {
    s.setBigDecimal(1, amount);
    s.setLong(2, fromId);
    s.executeUpdate(); // May already be committed!
}

// If the second statement fails, the first may already be committed.
try (Connection c = dataSource.getConnection();
     PreparedStatement s = c.prepareStatement(
             "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
    s.setBigDecimal(1, amount);
    s.setLong(2, toId);
    s.executeUpdate();
}
```

In standard `autoCommit=true` mode, each statement commits independently upon completion per JDBC/driver semantics. If the second statement cannot find the target account, violates a constraint, or loses connectivity, A's balance has dropped without B increasing.

Even when both blocks use **the same `Connection`**, leaving `autoCommit=true` does not wrap both SQL statements in one transaction. You must explicitly call `autoCommit=false` before executing the steps, then `commit()` **once after all succeed**, or `rollback()` on failure.

### Why not “just refund the money if the second statement fails”?

Attempting to fix a failure by issuing `UPDATE accounts SET balance = balance + ?` afterward is a **compensating transaction**, not equivalent to atomicity:

- The compensating statement itself can fail due to network issues, locks, or server errors.
- Another concurrent request may observe the deducted balance in the interim.
- If the error occurred after the credit to B actually executed but the reply was lost, an unchecked compensation can corrupt the total balance.
- Audit logs, triggers, and external systems may already have observed side effects that compensation cannot erase.

For two rows in the same transactional database, a **local transaction on one connection** is simpler and safer than manual compensation.

## 4. Transaction boundary and Connection lifecycle

Correct flow from the service's perspective:

```text
DataSource.getConnection()
          │
          ▼
   Check Connection state
          │
          ▼
    setAutoCommit(false)
          │
          ├─ Lock accounts in fixed order
          ├─ Check balance / currency
          ├─ INSERT transfer_log (reserve request_key)
          ├─ UPDATE debit A
          ├─ UPDATE credit B
          │
          ├─ If all steps PASS ──► commit()
          │
          └─ If any step FAILS ─► rollback()
          │
          ▼
  Restore state appropriately
          │
          ▼
    Connection.close()
          │
          └─ Pooled DataSource: usually returns handle to pool
```

**Roles:** the service owns the transaction boundary. Low-level data access helpers simply accept the passed-in `Connection`; they **never call `getConnection()`**, `commit()`, `rollback()`, or `close()` on that connection.

Key points:

- `DataSource` may be a connection pool, yet the `Connection` the app receives must still obey the JDBC contract.
- `Connection.close()` on a pooled datasource typically returns a **logical connection** to the pool rather than closing the physical socket.
- With `autoCommit=false`, SQL statements on the same connection participate in the transaction until commit/rollback (per DBMS).
- Restore `autoCommit` **only after the transaction has ended**. If `rollback()` fails, do not blindly call `setAutoCommit(true)` because that can commit a transaction whose state is unclear.
- If `commit()` throws a network error, server state may be **unknown**; a subsequent rollback is only a cleanup effort and proves nothing about whether commit occurred.
- Never hold a connection while waiting on HTTP calls, payment gateways, or slow user interaction; doing so prolongs lock retention and starves the pool.

## 5. Choosing the money type: `BigDecimal` instead of `double`

Never use `double` for balances or monetary amounts requiring exactness down to the currency's smallest unit:

```java
// Wrong for exact monetary modeling:
double amount = 0.1 + 0.2;
// Can evaluate to 0.30000000000000004 in binary floating point.
```

Use:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("125.50");
BigDecimal normalized = amount.setScale(
        2, RoundingMode.UNNECESSARY);

if (normalized.signum() <= 0) {
    throw new IllegalArgumentException(
            "Transfer amount must be positive");
}
```

- Construct `BigDecimal` from **decimal strings** or integer minor units, not `double` literals, to preserve exact input values.
- `RoundingMode.UNNECESSARY` rejects numbers with **more than two informative decimal places** rather than silently rounding money. For example, `"1.005"` must be rejected when the contract only accepts cents.
- `DECIMAL(19,2)` in the database must align with Java; precision and range limits must be validated.
- Use `BigDecimal.compareTo()` for **numeric value** comparison. `BigDecimal.equals()` also compares `scale`, so `1.0` and `1.00` are not `equals`.
- If the application supports multiple currencies, use an **explicit money model** containing currency and scale rather than an untyped `BigDecimal`.
- Never implicitly convert between two currencies. FX conversion involves exchange rates, fees, rounding, ledger entries, and distinct business rules.

In this example, both accounts and transfers use `USD` to keep the two-decimal-place rule clear.

## 6. Locking both accounts in a fixed order

Suppose two requests arrive concurrently:

```text
Request R1: transfer 101 → 202
Request R2: transfer 202 → 101
```

An implementation that locks accounts **sender first, receiver second** can deadlock:

```text
R1 locks account 101 ─────────┐
                              ├─ R1 needs lock on 202 (held by R2)
R2 locks account 202 ─────────┘
                              └─ R2 needs lock on 101 (held by R1)
```

To reduce this risk, every transfer in the example uses a **fixed lock order by ascending ID**:

```text
firstId  = min(fromId, toId)
secondId = max(fromId, toId)

SELECT ... WHERE id = firstId  FOR UPDATE
SELECT ... WHERE id = secondId FOR UPDATE

Only then:
  UPDATE source balance - amount
  UPDATE target balance + amount
```

`SELECT ... FOR UPDATE` is supported by many DBMSs with subtle differences (e.g., PostgreSQL, MySQL/InnoDB, Oracle); **it is not identical DML syntax across all databases**, and SQL Server typically uses different locking/hints. Implement and test against the target dialect.

**Consistent lock ordering reduces one class of deadlock; it does not eliminate all deadlocks.** Triggers, indexes, foreign keys, other transactions, or different table access orders elsewhere can still cause wait cycles. Callers must handle rollback errors and conditional retries.

### Why still write `WHERE balance >= ?` if rows are locked?

Locks keep cooperating transactions from reading/modifying the row concurrently in uncontrolled ways. `UPDATE accounts SET balance = balance - ? WHERE id = ? AND balance >= ?` also expresses the **invariant directly inside the write** and returns a row count to detect unexpected changes.

If another program bypasses the locking convention, this conditional update still acts as a useful safeguard. Meanwhile, the DB's `CHECK (balance >= 0)` constraint is an extra safety net, not a replacement for clean business-error checks in the service.

## 7. Complete Java code: `TransferService` managing one transaction

The example below uses **Java 8+**, standard JDBC, and a configured `DataSource`. The locking SQL illustrates DBs supporting `FOR UPDATE`. Each call to `transfer(...)`:

1. Validates inputs.
2. Borrows **one** `Connection`.
3. Starts a transaction with `setAutoCommit(false)`.
4. Locks and verifies both accounts in ascending ID order.
5. Inserts `request_key` into `transfer_log` within the transaction.
6. Debits the source account and credits the target account using parameterized SQL.
7. Calls `commit()` if all operations succeed; attempts `rollback()` on error.
8. Restores connection state only once the transaction has ended.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(
                dataSource, "dataSource");
    }

    public void transfer(TransferCommand command)
            throws SQLException {

        Objects.requireNonNull(command, "command");
        validate(command);

        // Same value used for both subtraction and addition.
        BigDecimal amount =
                command.amount.setScale(2, RoundingMode.UNNECESSARY);

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();

            // This example owns its local transaction; do not run
            // inside another framework/DAO-managed transaction.
            if (!originalAutoCommit) {
                throw new SQLException(
                        "Expected an unused auto-commit connection");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                // Keep the same lock order whether A->B or B->A.
                long firstId = Math.min(
                        command.fromAccountId, command.toAccountId);
                long secondId = Math.max(
                        command.fromAccountId, command.toAccountId);

                AccountSnapshot first = loadForUpdate(connection, firstId);
                AccountSnapshot second = loadForUpdate(connection, secondId);

                AccountSnapshot source =
                        first.id == command.fromAccountId ? first : second;
                AccountSnapshot target =
                        first.id == command.toAccountId ? first : second;

                if (!source.currency.equals(command.currency)
                        || !target.currency.equals(command.currency)) {
                    throw new TransferRejectedException(
                            "Source and target currency must match");
                }

                if (source.balance.compareTo(amount) < 0) {
                    throw new TransferRejectedException(
                            "Insufficient funds");
                }

                // Check unique key before altering balances;
                // insert log after locking accounts in fixed order.
                insertTransferLog(connection, command, amount);

                int debited = debit(connection,
                        command.fromAccountId, amount);
                if (debited != 1) {
                    throw new SQLException(
                            "Debit did not update exactly one account");
                }

                int credited = credit(connection,
                        command.toAccountId, amount);
                if (credited != 1) {
                    throw new SQLException(
                            "Credit did not update exactly one account");
                }

                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                if (!transactionEnded) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;

            } finally {
                // Restore only after commit/rollback succeeds.
                // If rollback fails, treat connection as having
                // indeterminate state.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static void validate(TransferCommand c) {
        if (c.fromAccountId == c.toAccountId) {
            throw new IllegalArgumentException(
                    "Source and target must differ");
        }

        if (c.requestKey == null
                || c.requestKey.trim().isEmpty()
                || c.requestKey.length() > 64) {
            throw new IllegalArgumentException(
                    "Invalid request key");
        }

        if (c.currency == null
                || !c.currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                    "Invalid currency code");
        }

        if (c.amount == null || c.amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Amount must be positive");
        }

        // Reject fractions unrepresentable in DECIMAL(19,2);
        // never silently round money.
        BigDecimal normalized = c.amount.setScale(
                2, RoundingMode.UNNECESSARY);

        if (normalized.precision() > 19) {
            throw new IllegalArgumentException(
                    "Amount exceeds DECIMAL(19,2)");
        }
    }

    private static void insertTransferLog(
            Connection connection,
            TransferCommand c,
            BigDecimal amount) throws SQLException {

        String sql =
                "INSERT INTO transfer_log " +
                "(request_key, source_account_id, target_account_id, " +
                "currency, amount) VALUES (?, ?, ?, ?, ?)";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, c.requestKey);
            statement.setLong(2, c.fromAccountId);
            statement.setLong(3, c.toAccountId);
            statement.setString(4, c.currency);
            statement.setBigDecimal(5, amount);

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                        "Expected one transfer log row");
            }
        }
    }

    private static AccountSnapshot loadForUpdate(
            Connection connection, long accountId) throws SQLException {

        String sql =
                "SELECT id, currency, balance " +
                "FROM accounts WHERE id = ? FOR UPDATE";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, accountId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new TransferRejectedException(
                            "Account was not found");
                }

                AccountSnapshot account = new AccountSnapshot(
                        rs.getLong("id"),
                        rs.getString("currency"),
                        rs.getBigDecimal("balance"));

                if (rs.next()) {
                    throw new SQLException(
                            "Primary key unexpectedly returned many rows");
                }
                return account;
            }
        }
    }

    private static int debit(
            Connection connection, long accountId,
            BigDecimal amount) throws SQLException {

        String sql =
                "UPDATE accounts " +
                "SET balance = balance - ?, version = version + 1 " +
                "WHERE id = ? AND balance >= ?";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setLong(2, accountId);
            statement.setBigDecimal(3, amount);
            return statement.executeUpdate();
        }
    }

    private static int credit(
            Connection connection, long accountId,
            BigDecimal amount) throws SQLException {

        String sql =
                "UPDATE accounts " +
                "SET balance = balance + ?, version = version + 1 " +
                "WHERE id = ?";

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setLong(2, accountId);
            return statement.executeUpdate();
        }
    }

    public static final class TransferCommand {
        public final String requestKey;
        public final long fromAccountId;
        public final long toAccountId;
        public final String currency;
        public final BigDecimal amount;

        public TransferCommand(
                String requestKey, long fromAccountId,
                long toAccountId, String currency,
                BigDecimal amount) {
            this.requestKey = requestKey;
            this.fromAccountId = fromAccountId;
            this.toAccountId = toAccountId;
            this.currency = currency;
            this.amount = amount;
        }
    }

    private static final class AccountSnapshot {
        private final long id;
        private final String currency;
        private final BigDecimal balance;

        private AccountSnapshot(
                long id, String currency, BigDecimal balance) {
            this.id = id;
            this.currency = currency;
            this.balance = balance;
        }
    }

    public static final class TransferRejectedException
            extends RuntimeException {

        public TransferRejectedException(String message) {
            super(message);
        }
    }
}
```

**Why return `void` instead of returning success on exceptions?** This example returns normally only after `commit()` succeeds **and connection-state cleanup raises no errors**. If the method throws `SQLException` at `commit()`, the caller **must not assume** the transaction failed on the server. A production API should distinguish `COMMITTED`, `REJECTED`, and `UNKNOWN / RECONCILIATION_REQUIRED` when proper verification mechanisms exist.

### Conditions required for this code to behave properly

- `Connection` comes from a `DataSource` backed by a real transactional database; the service **owns the local transaction**. Do not use this method as-is inside Spring `@Transactional` if Spring already owns the connection/transaction.
- `SELECT ... FOR UPDATE` must be supported by the database/driver. On SQL Server or other databases, use an equivalent verified locking strategy.
- `loadForUpdate()` acquires **locks on both rows** in ascending ID order before running either `UPDATE`.
- Both `UPDATE`s use the **same normalized `BigDecimal`**; no `double` arithmetic is performed in Java.
- `transfer_log` has primary key `request_key`, preventing two transfers with the same key from both committing when the database enforces uniqueness within transactions. **Handling duplicate commands to return idempotent responses still needs a separate branch** (Section 10).
- `TransferRejectedException` is unchecked; the `catch` block rolls back before rethrowing. You may replace it with a business result type as long as partial changes are never committed.
- `RoundingMode.UNNECESSARY` may throw `ArithmeticException` during validation; that runs **before acquiring a connection**, so it never taints a transaction.
- `requestKey` must be kept stable by the caller across retries **of the same business request**; never generate a new UUID on every timeout.
- External side effects such as email, message publishing, or payment-gateway calls **do not belong to the JDBC transaction** just because a Java method wraps them.

### An important note on cleanup errors

If `commit()` succeeds yet `setAutoCommit(originalAutoCommit)` or `close()` throws an error, the caller still receives a `SQLException`. Therefore, **“the method threw an error” does not mean “no money was transferred.”** Reconciliation based on `request_key` matters even when Java uses `try-with-resources` properly.

If rollback fails, the example skips resetting auto-commit while still letting `try-with-resources` call `close()`. Production pools must enforce a policy to **invalidate/evict suspect connections** per pool implementation; never rely on `close()` alone to guarantee the socket was discarded.

## 8. Running the example and checking results

Invocation snippet:

```java
import java.math.BigDecimal;

TransferService service = new TransferService(dataSource);

TransferService.TransferCommand command =
        new TransferService.TransferCommand(
                "transfer-demo-001", 101L, 202L,
                "USD", new BigDecimal("125.50"));

service.transfer(command);
```

`dataSource` is initialized by the application with permitted DB and pool configuration. After `transfer(...)` returns normally, inspect the DB with SQL:

```sql
SELECT id, currency, balance, version
FROM accounts
WHERE id IN (101, 202)
ORDER BY id;

SELECT request_key, source_account_id,
       target_account_id, currency, amount
FROM transfer_log
WHERE request_key = 'transfer-demo-001';
```

Expected results:

| Account | Currency | Balance after transfer | Version after transfer |
| --- | --- | ---: | ---: |
| 101 | USD | 874.50 | 1 |
| 202 | USD | 425.50 | 1 |

`transfer_log` contains **exactly one row** with `transfer-demo-001`, source `101`, target `202`, and `amount=125.50`.

Total balance remains `1,300.00`. Perform the verification read on a fresh connection after the transaction to be sure you observe **committed** data rather than uncommitted data on an old connection.

**Important for re-running the lab:** `request_key` is unique. Calling again with `transfer-demo-001` must not execute another transfer; in this implementation it hits a unique key violation and rolls back. To re-run the success path, reset the test DB fixture or supply a new request key **for an intentionally new transfer**. Never swap keys when retrying a real submitted request.

## 9. Four critical rollback scenarios

### 9.1. Insufficient source balance

Account A has `100.00` while the request tries to transfer `125.50`:

1. The service locks A and B in fixed order, then checks `source.balance < amount`.
2. `TransferRejectedException` is thrown before inserting a log row or updating balances.
3. The service calls `rollback()` to release locks and clean up the transaction.
4. **Both account balances and `transfer_log` remain unchanged.**

Reporting “insufficient funds” is trustworthy only when the transaction has discarded any temporary changes or confirmed rollback. If rollback fails, log the cleanup error and handle the connection per operational policy.

### 9.2. Target account does not exist

If `targetAccountId` has no row:

- `loadForUpdate()` on the target account detects the missing row before writing the transfer log.
- The service rolls back.
- Neither A is debited nor a transfer record is committed.

Foreign keys from `transfer_log` to both accounts provide a **database-level defense**, not a substitute for clear business messages. When another application concurrently deletes or edits accounts, DB constraints and locks still protect integrity; do not rely solely on Java existence checks.

### 9.3. An UPDATE fails mid-transaction

Suppose debiting A runs and updates the balance inside the transaction, yet crediting B fails due to a DB constraint/trigger or a deliberate test fault:

```text
BEGIN
  INSERT transfer_log                (uncommitted)
  UPDATE A balance = balance - 125.50
  UPDATE B ...                       → SQLException
ROLLBACK
```

After rollback:

- A returns to its original balance.
- B receives no funds.
- `transfer_log` has no committed record for that request.

This is the most important **atomicity verification test**. Do not simulate failure merely by placing an `if` check **before debit**, because that proves nothing about whether rollback can undo an already-executed write.

You can add a **test-only failure point after debit** in a test variant of the service, or configure a trigger/constraint on the test DB to reject the credit. Never place “throw fake error” logic inside production transfer paths.

### 9.4. Failure right after `commit()` or lost connection

The sequence may look like:

```text
Java application                     DB server
----------------                     ---------
UPDATE A/B succeeded     ─────────► Changes in transaction
COMMIT                   ─────────► Commit completes
                         ◄── X ─── Network drops before reply
Java receives SQLException
```

At this point, the application **cannot be certain** whether the server committed. Even if a subsequent `rollback()` succeeds on the client, it does not prove the earlier transaction failed to commit. Therefore:

- Do not generate a new `request_key` and immediately call `transfer(...)` again.
- Query committed state over a fresh connection using the stable `request_key`.
- If a matching record exists **and the data/transaction contract guarantees it was written atomically**, you can confirm it was applied.
- If absent, be careful to query from the **primary / a suitably consistent source**, rather than reading a lagging replica and claiming no transfer happened.
- If still indeterminate, report **reconciliation required / unknown outcome**, never a false success or false failure.

## 10. Idempotency: primary keys are not the whole solution

In real APIs, clients may resend the same request due to lost responses, retries, or double-clicks. If each request debits and credits again, each individual transaction is still **atomic**, yet the business transfer executes **twice**.

### Request keys must have stable scope and semantics

Example:

```text
request_key = "transfer-8c51..."  (generated once by caller)
from        = 101
to          = 202
currency    = USD
amount      = 125.50

Retry: reuse the EXACT request_key and EXACT business payload.
```

`request_key` must be unique within its defined scope. In multi-tenant or multi-client systems, consider a composite primary key `(tenant_id, request_key)` while verifying the caller is authorized on the source account. This simple example uses a table-wide unique `request_key`.

### Why insert into `transfer_log` before changing balances?

`transfer_log` stores the request key inside the transaction. In the example, the service **locks both accounts in ascending ID order first**, then inserts into `transfer_log` **before the two balance updates**. This order also avoids letting the INSERT's foreign-key checks acquire reference locks ahead of the service's deliberate ordered row locks; exact FK locking behavior still depends on the DBMS. If two transactions share a key:

1. At most one transaction may **commit** that `request_key` under the unique constraint.
2. The other may wait on locks/constraints, receive a duplicate key error, or roll back on conflict.
3. Both transactions cannot commit with the same primary key **when the database enforces uniqueness properly**.

However, catching a duplicate-key `SQLException` **is not a verified idempotent response**. You must roll back the failed transaction, read the committed record, and compare all fields:

| Field | Must match the retried command? |
| --- | --- |
| `request_key` | Yes |
| `source_account_id` | Yes |
| `target_account_id` | Yes |
| `currency` | Yes |
| Normalized decimal `amount` | Yes |
| Tenant/principal/authorization | Must still be enforced per application security |

If the key exists with different details, return an **idempotency conflict** rather than treating it as an already-applied valid transfer.

### Verification flow on duplicate or unknown commit

```text
Command transfer(request_key, from, to, amount)
             │
             ▼
     Attempt write transaction
         /           \
      Commit       Duplicate/timeout/error
        │                 │
        ▼                 ▼
   Confirm OK      Rollback/cleanup if needed
                          │
                          ▼
               Read transfer_log from a source
               with appropriate consistency
                    /          \
             Record found    Not found yet
                │               │
          Compare payload   Assess commit /
            /      \        replication state
         Match    Mismatch       │
          │         │            ▼
    ALREADY_APPLIED CONFLICT  Bounded RETRY
                              or NEED_RECONCILIATION
```

**Warning:** Do not catch a duplicate key and immediately run a `SELECT` inside the same failed transaction assuming it remains usable. PostgreSQL, for instance, places a transaction into an **aborted** state after an error; roll back first before starting the verification read. Duplicate-key rules and codes vary across drivers and databases.

A `transfer_log` recording every completed transfer enables state verification if it is an **authoritative source**, yet production must also account for crashes across services, replication lag, log immutability, retention, and update/delete privileges. Never claim “system-wide exactly-once” simply because you have a unique key.

## 11. Concurrent requests and transaction locking

### Example 1 — Two requests debiting the same account

Suppose A has `100.00`. Two independent transactions both try to transfer `80.00` from A to different recipients:

```text
Tx1: A → B, amount 80.00
Tx2: A → C, amount 80.00
```

If code used an ordinary `SELECT balance` and computed `newBalance` in Java, both could see `100.00` and write corrupted balances (lost update or double spend depending on implementation). Here, two mechanisms work together:

- `SELECT ... FOR UPDATE` locks the source row as supported by the database, forcing the second transaction to wait.
- `UPDATE ... WHERE balance >= ?` enforces the condition at write time rather than relying blindly on an earlier read.

On a database properly enforcing row locking, only one transaction can debit `80.00`; the other sees insufficient funds or encounters a classifiable transaction error. **Both must never succeed when source funds are insufficient.**

### Example 2 — Two requests transferring in opposite directions

Tx1 transfers A → B and Tx2 transfers B → A. Both lock **smaller ID first, larger ID second**, never sender-first. Consistent ordering prevents simple wait cycles between two accounts.

Nevertheless, if another DAO updates additional tables or uses reverse lock ordering, deadlocks can still occur. When a deadlock or serialization failure happens:

1. Confirm the transaction was rolled back per DB and driver contract.
2. Never retry just the final `UPDATE` inside a failed transaction.
3. If the operation is safe to retry, start a **new transaction**, reuse the **same request key**, re-read balances, and re-check conditions.
4. Bound retry counts, add backoff/jitter, and respect the request deadline.
5. Never automatically retry when `commit()` had an unknown outcome.

### Does isolation have to be `SERIALIZABLE`?

Not necessarily. For a two-row transfer, ordered row locking plus conditional `UPDATE`s typically protect the stated invariants when the database honors its contract. Different isolation levels alter blocking, snapshots, and errors; **do not reflexively crank isolation to the highest level**, as doing so can increase contention and rollbacks.

If business logic adds multi-row invariants like “the total balance across a group must stay above a threshold,” locking just two accounts may not suffice; examine locking scope, isolation, and write-skew tests. Base decisions on the **invariants to protect**, not just isolation level names.

## 12. Error-and-action matrix

| Error or outcome | Transaction reaction | API / business reaction |
| --- | --- | --- |
| Insufficient funds | Roll back partial work | Reject cleanly, no automatic retry |
| Missing account | Roll back | Report invalid account without leaking other tenants' data |
| Currency mismatch | Roll back | Reject; never convert currencies silently |
| `debit.executeUpdate() == 0` | Roll back | Check insufficient funds/conflict; never report success |
| `credit.executeUpdate() != 1` | Roll back | Report error, reconcile account and schema |
| Duplicate `request_key` | Roll back failed transaction | Read committed log and compare payload; return already-applied or conflict |
| Deadlock / serialization rollback | Roll back/clean up per DB | Retry **entire transaction** if safe and within deadline |
| Query timeout mid-write | Attempt rollback if transaction owner | Do not assume server didn't write; verify transaction |
| Pool borrow timeout **before SQL** | Business transaction not started | May retry with bounds if deadline remains |
| Error during `commit()` | Attempt cleanup, though state may be unknown | Reconcile; do not blindly retry |
| Rollback failed | Suspect connection | Log secondary error, invalidate/evict per pool, do not blindly reset auto-commit |
| `close()` or state-reset error post-commit | Log that transaction committed if known | Do not re-transfer just because cleanup failed |

Do not classify errors solely by inspecting `SQLException.getMessage()` text. Prefer `getSQLState()`, `getErrorCode()`, exception subclass, `getNextException()`, and **which phase** failed. Vendor codes for duplicate keys, deadlocks, lock waits, and serialization vary across DBMSs.

**Exceptions do not replace a return contract.** A production service should differentiate business rejections, conflicts, transient errors, and unknown outcomes so the API layer does not accidentally return `500` and prompt the client to generate a new key and send a second transfer.

## 13. Integration testing: real rollback must be observed

Unit tests with a mocked `PreparedStatement` can check setter calls and invocations, yet **cannot prove** the database rolled back two `UPDATE`s or locked properly under concurrency.

Your primary test suite must run against a **real test-environment database** with the corresponding transactional engine, constraints, and isolation. Tests can use JUnit 5, a dedicated test database/schema, and fixture resets before each scenario.

### Minimum test matrix

| Test case | Fixture | Expected behavior |
| --- | --- | --- |
| Happy path | A=1000.00, B=300.00 | A=874.50, B=425.50, one `transfer_log` row |
| Insufficient funds | A=100.00, B=300.00, amount=125.50 | Both balances unchanged, no transfer log |
| Missing recipient | A exists, B missing | A not debited, no committed log |
| Identical source and target | `fromId == toId` | Rejected before acquiring connection |
| Mismatched currencies | A=USD, B=EUR | Rollback, balances unchanged |
| Zero or negative amount | `0.00`, `-1.00` | Rejected before SQL |
| Fractional cents outside contract | `1.005` | Rejected, not silently rounded |
| Failure **after debit** | Inject SQL exception on credit in test DB | Debit rolled back too, no log |
| Duplicate request key, same payload | Run committed command, call again | No second transfer; API handles idempotency |
| Duplicate key, different payload | Same key, different amount/to | Return conflict, balances untouched |
| Two requests debiting A | A only covers one transfer | Never overdraws or double-spends |
| Opposite concurrent transfers | A→B and B→A simultaneously | Total conserved; locks/deadlocks handled if any |
| Serialization / deadlock | Two connections conflict | Failed transaction cleaned up; bounded retry |
| Unknown commit outcome | Fault injection in isolated environment | No money replayed; reconciliation executed |
| Connection pool return | Repeated borrow/close | No leaked connections, transaction state restored |

Some scenarios (especially unknown commit) require **fault injection** or a controllable DB proxy; never intentionally drop connections on production.

### JUnit 5 happy-path example

Assumes the test fixture initialized A=1000.00, B=300.00 and the test `request_key` does not exist yet. The test uses a real `DataSource` and a `readBalance(...)` helper to verify post-commit state.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;

public final class TransferServiceIT {
    // Initialized by the project's test framework/config.
    private DataSource dataSource;

    @Test
    void transfersAtomically() throws SQLException {
        TransferService service = new TransferService(dataSource);

        service.transfer(new TransferService.TransferCommand(
                "it-transfer-001", 101L, 202L,
                "USD", new BigDecimal("125.50")));

        assertEquals(
                0,
                readBalance(101L).compareTo(
                        new BigDecimal("874.50")));
        assertEquals(
                0,
                readBalance(202L).compareTo(
                        new BigDecimal("425.50")));
    }

    private BigDecimal readBalance(long id) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "SELECT balance FROM accounts WHERE id = ?")) {

            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new AssertionError("Account is missing");
                }
                BigDecimal balance = rs.getBigDecimal(1);
                if (rs.next()) {
                    throw new AssertionError("Duplicate account");
                }
                return balance;
            }
        }
    }
}
```

**This is a test skeleton**, not a standalone runnable class unless `dataSource` is injected/initialized and the fixture is reset. In real projects, use `@BeforeEach`, a test extension/container, or a controlled test fixture to seed initial state and clean up. Also check `transfer_log` with `SELECT COUNT(*)` and total balance.

If the test itself is wrapped in a test framework's auto-rolling-back transaction, verification reads might observe **uncommitted data in the same scope** and hide bugs. To prove `TransferService` commits at its own boundary, read postconditions from a separate connection **after the service finishes**.

## 14. Testing failure after debit: proving atomicity, not just exception handling

To prove rollback, an error must happen **after the debit has executed** and before the transaction commits. A safe teaching approach uses a test database and a controlled test-specific helper.

Test flow:

```text
1. Seed accounts: A=1000.00, B=300.00
2. BEGIN TRANSACTION on Connection C
3. UPDATE A SET balance = balance - 125.50
4. Verify debit affected exactly one row
5. Intentionally trigger SQLException (fault injection after debit)
6. ROLLBACK on the same Connection C
7. Acquire a different Connection D, SELECT A and B again
8. Assert A=1000.00, B=300.00
```

Core illustrative code, **for tests only**:

```java
// Test helper, not the production transfer path.
Connection c = dataSource.getConnection();
try {
    c.setAutoCommit(false);

    try (PreparedStatement debit = c.prepareStatement(
            "UPDATE accounts SET balance = balance - ? WHERE id = ?")) {
        debit.setBigDecimal(1, new BigDecimal("125.50"));
        debit.setLong(2, 101L);
        if (debit.executeUpdate() != 1) {
            throw new AssertionError("Debit test setup failed");
        }
    }

    // Deliberately simulate failure after debit but before credit.
    throw new SQLException("Injected failure after debit");

} catch (SQLException failure) {
    c.rollback();
    // Test then re-reads A/B on a fresh connection.
} finally {
    c.close();
}
```

This is a condensed test of **JDBC rollback**. Real tests must handle rollback failures and auto-commit state strictly, use `try-with-resources` appropriately, and never swallow setup or cleanup errors. To test **`TransferService` itself**, instead of duplicating SQL, inject a fault at the repository/test-database layer causing the **credit** step to fail after debit, then check balances and logs from a fresh connection.

Simply asserting `assertThrows(SQLException.class, ...)` without querying balances back does not prove atomicity.

## 15. Concurrency testing with two connections

Contention tests require **two independent active physical/logical connections**, each owned by its own thread. Never share a single `Connection` across two threads assuming standard JDBC guarantees thread safety.

Coordination example:

```text
Worker T1                         Worker T2
---------                         ---------
DataSource.getConnection()        DataSource.getConnection()
setAutoCommit(false)              setAutoCommit(false)

SELECT account 101 FOR UPDATE     SELECT account 101 FOR UPDATE
   holds lock / proceeds             waits or rejected per DB

UPDATE ...                        UPDATE ... once allowed
COMMIT or ROLLBACK                COMMIT or ROLLBACK
```

Use `CountDownLatch` or `CyclicBarrier` to align both transactions at specific points, and enforce test timeouts so CI cannot hang indefinitely. Verify:

- **No negative balances** after two competing requests.
- Total balance across the two/three accounts remains unchanged when there are no fees.
- No two transfer rows share the same `request_key`.
- If a transaction becomes a deadlock victim, none of its partial changes commit.
- After transactions complete, the pool recovers all connections and no locks remain held.
- SQLState/vendor codes and blocking behavior match the **real driver/database**.

**Never hardcode “transaction T1 must win.”** The database may choose different deadlock victims or schedule differently, yet business invariants must always hold.

A `SERIALIZABLE` transaction may throw a serialization failure instead of returning “insufficient funds” as under `READ_COMMITTED`; tests must verify **correctness** and classify valid failure modes per environment.

## 16. Reconciliation queries and anomaly detection

Do not simply check an API's “transfer succeeded” message and ignore data postconditions. With the test data:

```sql
SELECT
    SUM(balance) AS total_balance
FROM accounts
WHERE id IN (101, 202);

SELECT COUNT(*) AS transfer_count
FROM transfer_log
WHERE request_key = ?;
```

The second query must use `PreparedStatement` and bind `request_key` when run in an application; the placeholder emphasizes parameterized SQL.

After a successful transfer, expected values:

```text
total_balance = 1300.00
transfer_count = 1
```

**Warning about sum reconciliation:** summing two accounts is only a local invariant in this no-fee, no-interest, single-currency, closed example. In production with many concurrent transfers, reading sums at different moments without a shared snapshot can yield hard-to-interpret numbers. Reconcile using consistent snapshots, ledgers, and authoritative event sources rather than naive sums of a few live rows.

### Why do financial systems typically use double-entry ledgers?

A `balance` table shows current state without proving every change originated validly. A **double-entry ledger** records each transaction as balanced entries (debit and credit sides) sharing a transaction ID, providing immutability and historical auditability.

In production, `accounts.balance` can be treated as a precomputed balance or materialized state while the ledger serves as the authoritative source. All ledger writes and corresponding balance updates still require proper transactions, constraints, and reconciliation. This lab uses `transfer_log` to introduce recording an event inside a transaction, **without claiming it is a full accounting ledger**.

## 17. Integrating with Spring or a transaction manager

`TransferService` in Section 7 calls `setAutoCommit(false)`, `commit()`, and `rollback()` itself. That fits when **the service truly owns the `Connection` and local JDBC transaction**. With Spring `@Transactional`, the design differs:

```java
// Conceptual example with Spring JdbcTemplate:
@Transactional
public void transfer(TransferCommand command) {
    // repository.insertTransferLog(...)
    // repository.lockAccountsInFixedOrder(...)
    // repository.debit(...)
    // repository.credit(...)
    // Do NOT call Connection.commit()/rollback() here.
}
```

When using Spring, make sure every repository participates in the **same transaction manager and same target `DataSource`**, typically via `JdbcTemplate` or `DataSourceUtils`. Calling `dataSource.getConnection()` directly on a raw pool inside a DAO can open a **connection outside Spring's transaction**, allowing debit and credit to commit independently despite `@Transactional`.

Keep Spring specifics in mind:

- Transactional methods must be invoked through the transaction proxy/mechanism; ordinary self-invocation bypasses the interceptor.
- `DataAccessException` is unchecked and normally triggers rollback by default; checked `SQLException` needs `rollbackFor` if it escapes the method.
- `REQUIRES_NEW` creates an independent transaction; it is **inappropriate** for just the credit step when debit and credit must be atomic.
- A local transaction on one `DataSource` does not cover two different databases or external HTTP/email calls.

**Choose one transaction owner**; never let Spring coordinate while manually committing or closing connections bound to Spring's transaction.

## 18. Performance and operations

A successful transfer executes several SQL operations. Performance optimization **must never trade away atomicity**:

| Metric | Purpose |
| --- | --- |
| `jdbc.acquire.duration` | Measure time spent waiting to borrow a connection from the pool |
| `transfer.transaction.duration` | Measure how long transactions and locks are held |
| `jdbc.statement.duration` by operation | Identify whether lock, debit, credit, or log insert is slow |
| Pool `active/idle/pending` | Detect connection pool saturation |
| Deadlock/serialization failure rate | Track contention and retry behavior |
| `commit()/rollback()` failures | Detect indeterminate transaction outcomes |
| Duplicate request key rate | Measure repeated requests; distinguish valid retries from conflicts |
| Balance invariant/reconciliation alerts | Detect discrepancies needing investigation |

Keep transactions **short**, and never call external services while holding locks on both rows. `WHERE id = ?` queries must use primary keys; never full-table scan to lock rows. Increasing pool size will not fix deadlocks or slow SQL holding connections too long.

**Timeouts exist at multiple layers:** pool borrow timeout, connect/login timeout, query timeout, network timeout, and request deadline. They do not share the same scope. `Statement.setQueryTimeout(seconds)` does not guarantee the entire transfer finishes within the deadline, and `cancel()` does not prove rollback. If a request has a deadline, budget time before each step and still clean up the transaction on expiration.

### Do not log secrets or sensitive financial data

Log fixed operation names, phases (`acquire`, `lock`, `debit`, `credit`, `commit`, `rollback`), trace IDs, SQLState/vendor codes, and outcomes. Never log passwords, JDBC URLs with secrets, raw SQL parameters, account holder details, or exact balances to unauthorized logging systems.

`request_key` is useful for reconciliation but should not be a **metric label** due to high cardinality; keep it in authorized, protected internal logs.

## 19. Pre-completion checklist

- [ ] Source and target accounts differ, exist, and share the same currency.
- [ ] Amounts use `BigDecimal` with valid scale/precision, never `double`.
- [ ] Both `UPDATE`s and `transfer_log` share the **same `Connection` and transaction**.
- [ ] `setAutoCommit(false)` runs before any write SQL in the transaction.
- [ ] Both rows are locked in a consistent order and tested on a real DB/driver.
- [ ] Debit uses `balance >= amount` and asserts update count equals `1`.
- [ ] Credit asserts update count equals `1`, never reporting success when an account is missing.
- [ ] `commit()` runs only after all steps succeed.
- [ ] `rollback()` runs on failure; auto-commit is not reset if rollback fails.
- [ ] Handling exists for suspect connections and unknown commit outcomes.
- [ ] `request_key` stays stable across retries, with a unique constraint and reconciliation lookup.
- [ ] Inputs are validated/authorized, and all SQL uses `PreparedStatement`.
- [ ] Unit and integration tests cover happy path, insufficient funds, failure between debit/credit, duplicate keys, and concurrency.
- [ ] Post-transaction state is read from a separate connection to verify **committed data**.
- [ ] Lock/network fault tests are never run against production databases.

## 20. Extension exercises

### Exercise 1 — Transfer with fee

Add a fee-collection account and a flat fee. When transferring `125.50` with a `1.00` fee, specify clearly **whether the sender pays 126.50 total or the recipient receives 124.50**, then write three balanced updates matching that policy. All writes must be in **one transaction**. Verify sum conservation across **all three accounts including the fee account**, not just A+B.

### Exercise 2 — Idempotent API layer

Design an API accepting a client-generated `request_key` with a per-tenant unique constraint. On duplicate:

1. Roll back the failed transaction.
2. Read the committed transfer from a suitably consistent source.
3. Compare source, target, currency, amount, and tenant.
4. Return already-applied if identical; return conflict if the key was reused for a different payload.
5. On unknown commit outcomes where data cannot yet be verified, return reconciliation-required.

Never generate a new request key just because a `SQLException` occurred.

### Exercise 3 — Concurrent transfers

Create two workers transferring 101→202 and 202→101 over two independent connections. Compare behavior before and after applying ascending-ID lock ordering. Record lock wait times, deadlock/serialization errors, total balance, and number of committed transfer log rows.

### Exercise 4 — Double-entry ledger

Design a `ledger_entries` table with transfer ID, account, signed amount or debit/credit side, currency, and timestamp. Enforce that the sum of signed amounts per currency equals `0` for every transfer. Write ledger entries in the **same transaction** as account updates; design a reconciliation query by request key.

### Exercise 5 — Timeouts and unknown commit outcomes

In an isolated fault-injection environment, interrupt the reply while `commit()` is in progress. Query `transfer_log` on the primary afterward; explain why **you cannot** use the client exception to prove the transaction did not commit. Implement an idempotent retry policy with a time budget.

### Self-check questions

- Are two `UPDATE`s run through the same `DataSource` automatically atomic? Why are the same `Connection` and `autoCommit=false` required?
- If `debit.executeUpdate() == 1` but `credit.executeUpdate() == 0`, what must happen before the service reports an error?
- Why is `BigDecimal("125.50")` preferable to `double 125.50`?
- Why can locking sender-first, receiver-second deadlock under bidirectional transfers?
- What does `UPDATE ... WHERE balance >= ?` protect beyond `SELECT ... FOR UPDATE`?
- On a duplicate `request_key`, why can't you automatically return `SUCCESS` without comparing payloads?
- If `commit()` loses connectivity, does calling `rollback()` afterward prove the transaction did not commit?
- Why must two concurrent transactions each transferring `80.00` from an account holding `100.00` never both succeed?
- Does `Connection.close()` on a pooled `DataSource` necessarily close the physical connection?
- Under Spring `@Transactional`, why can a DAO opening a raw `Connection` break atomicity?
- Why is asserting an exception in a test insufficient to prove rollback?
- What else does a production financial system need beyond the example's `accounts` and `transfer_log` tables?

## 21. Summary

1. **A transfer spanning multiple changes must share one transaction:** debit, credit, and transfer logging commit or roll back as a unit.
2. **One party owns `Connection` and the transaction boundary.** Borrow from `DataSource`, parameterize SQL with `PreparedStatement`, check update counts, and commit or roll back properly.
3. **Enforce invariants in SQL and schema:** sufficient balance, exact DECIMAL columns, valid accounts/currency, and DB constraints.
4. **Lock accounts consistently and test concurrency:** lock ordering reduces deadlocks, while conditional debits and DB transactions protect data under contention.
5. **Idempotency and unknown commits are distinct from atomicity:** a transaction may be atomic yet still double-transfer on retries without proper keys and reconciliation.
6. **Verify rollback and cleanup:** failed rollbacks or commit-time errors require careful handling of connections and business state.
7. **Test against a real DB:** happy paths, insufficient funds, post-debit failures, duplicate keys, and concurrency all require verifying post-transaction DB state rather than trusting mocks.

**Conclusion:** Transferring money between two accounts is the quintessential integrated lab demonstrating **JDBC transactions**: both balances and the transfer record are complete only when committed together. Combining `BigDecimal`, conditional SQL, ordered locking, database constraints, rollback, idempotency, and integration testing builds a sound foundation; a real financial system also requires double-entry ledgers, reconciliation, and comprehensive security and operational controls.
