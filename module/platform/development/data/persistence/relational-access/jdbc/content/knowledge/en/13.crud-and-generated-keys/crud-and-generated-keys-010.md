# Designing Conditional Updates Based on Record Versions

In a Java application using **JDBC**, multiple users or processes can read and then modify the same row in a relational database concurrently. If every operation simply runs `UPDATE ... WHERE id = ?`, a later updater's change can silently overwrite the earlier updater's result. This is a form of **lost update**.

In the **CRUD and Generated Keys** chapter, this lesson shows how to design **version-based conditional updates** (*optimistic locking* or *optimistic concurrency control*): each row has a `version` column, the application reads both data and version, and accepts an update only when the current version still equals the version that was read.

The technique uses familiar JDBC APIs: `DataSource` supplies connections, `ResultSet` reads the version, `PreparedStatement` runs parameterized SQL, and `executeUpdate()` reports how many rows were updated. It fits cases where conflicts are infrequent and you do not want to hold database locks across the entire time a user views or edits data.

## 1. The Problem: Reading the Same Data and Overwriting Each Other

Suppose a product row has price `100.00`. Two staff members both open the edit screen:

| Step | User A | User B | Price in DB |
| --- | --- | --- | --- |
| 1 | Reads price `100.00` | | `100.00` |
| 2 | | Reads price `100.00` | `100.00` |
| 3 | Saves price `110.00` | | `110.00` |
| 4 | | Saves price `120.00` | `120.00` |

If both run:

```sql
UPDATE products
SET price = ?
WHERE id = ?;
```

then both statements can succeed. User A receives no warning that their change was overwritten. Running a `SELECT` right before `UPDATE` does not eliminate this bug: another transaction can modify the data **between the read and the write**.

The solution is to store an integer version, such as `version = 7`. When saving, both A and B submit the version `7` they read:

```sql
UPDATE products
SET price = ?, version = version + 1
WHERE id = ? AND version = ?;
```

Whichever update succeeds first changes `version` from `7` to `8`. The other no longer matches `WHERE version = 7` and updates **0 rows**. The application detects that the data changed and can prompt the user to reload or resolve the conflict.

```mermaid
sequenceDiagram
    participant A as User A
    participant DB as Database
    participant B as User B
    A->>DB: SELECT id, price, version
    DB-->>A: price=100, version=7
    B->>DB: SELECT id, price, version
    DB-->>B: price=100, version=7
    A->>DB: UPDATE ... WHERE id=42 AND version=7
    DB-->>A: 1 row; version becomes 8
    B->>DB: UPDATE ... WHERE id=42 AND version=7
    DB-->>B: 0 rows; conflict detected
```

The key point is that **checking the version and writing the data happen inside the same `UPDATE` statement**. The database performs the conditional check and mutation as a single atomic update on the qualifying row; application code cannot replicate this safely using two unprotected check-then-write steps.

## 2. Table Design and Version Column Contract

The examples use a products table:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(18, 2) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT chk_products_price CHECK (price >= 0),
    CONSTRAINT chk_products_version CHECK (version >= 0)
);
```

This is illustrative SQL following common syntax; `CHECK` support, key-generation syntax, and numeric types may differ across DBMSs. Column `id` identifies the row via primary key, whereas `version` is a **version counter for concurrency control**. Both serve separate purposes: `id` may be DBMS-generated upon `INSERT`, while `version` typically starts at `0` and increments whenever the row is modified.

Rules that **every write path** must follow:

1. `version` is always `NOT NULL` with an explicit initial value.
2. Every row modification subject to conflicts must use `WHERE id = ? AND version = ?` and increment the version—including other APIs, background jobs, and manual SQL scripts.
3. Version increments **together with** a successful update, in the **same `UPDATE` statement** or an equivalent DBMS-controlled mechanism. Never read the version and run a separate `UPDATE` afterward to increment it.
4. Never let the client supply the new version in `SET`. Use `version = version + 1` on the DB side to prevent incorrect next versions.
5. Return the version together with the data on read, then send it back on the update request. This is the **expected version**.

Using `BIGINT` greatly reduces overflow risk, though you should still plan for extreme boundary cases. Never arbitrarily reset `version = 0` on an active row, as an old version might accidentally match again (*ABA problem*).

**Note:** only writes that participate in incrementing the version are detected. If a batch job updates `price` while bypassing `version`, a user's stale screen can still update successfully and overwrite the job's data.

## 3. The Read → Edit → Conditional Update Flow

The basic interaction has three steps:

1. **Read data:** `SELECT id, price, version FROM products WHERE id = ?`, returning both `version` and data.
2. **Build edit request:** the user changes the price while the client keeps the `expectedVersion` it read. The time the user spends editing **does not stay inside a long-lived JDBC transaction**.
3. **Conditional update:** `UPDATE ... WHERE id = ? AND version = ?` and inspect `executeUpdate()`.

| Updated Row Count | Meaning with Primary Key `id` | Handling |
| --- | --- | --- |
| `1` | Version matched; update was executed. | Confirm success once transaction commits if inside a transaction. |
| `0` | No row matched both `id` and `expectedVersion`. | Return not-applied outcome; row may be deleted or version changed. |
| Greater than `1` | Abnormal for primary key `id` condition. | Inspect SQL/schema; do not treat as normal success. |

Because the row might not exist, **`0` does not by itself prove a version conflict occurred**. A follow-up `SELECT` can help distinguish "deleted" versus "updated," though data can still change again after that query. The most accurate and stable conclusion from the `UPDATE` is: **the current request was not applied**.

An API read response might return:

```json
{
  "id": 42,
  "price": 100.00,
  "version": 7
}
```

When updating, the client sends `id = 42`, `newPrice = 110.00`, and `expectedVersion = 7`. Depending on the API contract, the application may use a JSON `expectedVersion` field or an HTTP precondition such as `If-Match` with an ETag derived from the version. Do not treat a bare version number as a valid ETag unless you properly define and handle the HTTP syntax and precondition rules.

## 4. Complete JDBC Example: Reading and Updating Product Price

The Java example below uses `DataSource`, `PreparedStatement`, `ResultSet`, `BigDecimal`, `Optional`, and `try-with-resources`. To keep focus on version control, the code assumes standalone operations running on auto-commit connections (the usual default of connection pools) and an existing table.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class ProductRepository {
    private final DataSource dataSource;

    public ProductRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Optional<ProductSnapshot> findById(long productId)
            throws SQLException {
        String sql = "SELECT id, price, version "
                   + "FROM products WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, productId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new ProductSnapshot(
                        rows.getLong("id"),
                        rows.getBigDecimal("price"),
                        rows.getLong("version")));
            }
        }
    }

    // true: 1 row updated; false: no row matched the condition.
    public boolean updatePrice(long productId, long expectedVersion,
                               BigDecimal requestedPrice) throws SQLException {
        Objects.requireNonNull(requestedPrice, "requestedPrice");
        if (productId <= 0 || expectedVersion < 0
                || expectedVersion == Long.MAX_VALUE
                || requestedPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid update input");
        }

        // Validate/normalize data before borrowing a Connection.
        BigDecimal price = requestedPrice.setScale(
                2, RoundingMode.UNNECESSARY);

        String sql = "UPDATE products "
                   + "SET price = ?, version = version + 1 "
                   + "WHERE id = ? AND version = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, price);
            statement.setLong(2, productId);
            statement.setLong(3, expectedVersion);

            int updatedRows = statement.executeUpdate();
            if (updatedRows == 1) {
                return true;
            }
            if (updatedRows == 0) {
                return false;
            }
            throw new SQLException("Unexpected update count: " + updatedRows);
        }
    }

    public static final class ProductSnapshot {
        public final long id;
        public final BigDecimal price;
        public final long version;

        public ProductSnapshot(long id, BigDecimal price, long version) {
            this.id = id;
            this.price = Objects.requireNonNull(price);
            this.version = version;
        }
    }
}
```

Usage example:

```java
ProductRepository repository = new ProductRepository(dataSource);

ProductRepository.ProductSnapshot product =
        repository.findById(42L)
                  .orElseThrow(() -> new IllegalStateException(
                          "Product not found"));

// The user may take many seconds or minutes before clicking Save.
boolean applied = repository.updatePrice(
        product.id, product.version, new BigDecimal("110.00"));

if (!applied) {
    System.out.println("Data has changed or product no longer exists.");
    // Reload the record and let the user decide whether to save again.
}
```

**Why is this safer than a plain `SELECT` followed by `UPDATE`?**

- `findById` returns both `price` and `version` from a single read; `updatePrice` uses **this version**, never quietly re-reading a newer version right before writing.
- Parameterized SQL avoids concatenating prices and IDs directly into SQL statements.
- `WHERE id = ? AND version = ?` and `version = version + 1` execute in the same SQL statement. Two requests sending the same version cannot both succeed sequentially without one detecting the version change.
- `executeUpdate()` indicates whether the request was applied. A `false` result signifies a **condition conflict or missing row**, distinct from a JDBC `SQLException`.
- `try-with-resources` closes `ResultSet`, `PreparedStatement`, and `Connection`; with a pool, closing a connection normally returns it to the pool.

**Limitations:** the snippet assumes `id` is the primary key, prices fit `DECIMAL(18, 2)`, no triggers silently increment versions, and other writers obey the same convention. If `Connection` uses `autoCommit=false`, you must explicitly `commit` or `rollback`; `executeUpdate()` succeeding alone does not mean the transaction has been finalized.

## 5. Business Rules Must Stay in the `UPDATE` Condition When Needed

Checking `version` solves the problem of a row changing since it was read. It **does not replace** business conditions such as "do not oversell stock," "only cancel pending orders," or "disallow negative balances."

Example of deducting inventory while protecting both version and quantity:

```sql
UPDATE inventory
SET available = available - ?,
    version = version + 1
WHERE product_id = ?
  AND version = ?
  AND available >= ?;
```

With `PreparedStatement`, bind `quantity`, `productId`, `expectedVersion`, and repeat `quantity` as the fourth parameter. The `available >= ?` condition ensures deduction never makes remaining stock negative when the DBMS applies the conditional update. An `UPDATE` returning `0` here can mean **missing row, version mismatch, or insufficient stock**; to tell the user why, read the current state while accepting that state could change again.

Example of transitioning order status:

```sql
UPDATE orders
SET status = 'CANCELLED',
    version = version + 1
WHERE id = ?
  AND version = ?
  AND status = 'PENDING';
```

Here, version prevents acting on a stale snapshot, while `status = 'PENDING'` enforces "only cancel pending orders." Both must be checked inside the same SQL statement. Never move critical invariants into a Java `if` operating solely on previously read data.

### Modifying Multiple Fields

When updating a subset of fields, put only the fields the user truly intends to edit in `SET`; submitting a full stale record could accidentally overwrite unrelated fields if any write path bypasses version checks. Still, **one `version` column per row** means changing any column bumps the version, so two updates to independent fields will still conflict if both use `WHERE version = ?`. This is a consistency trade-off against concurrency; if independent sections are updated frequently, consider splitting them into separate rows or tables where business semantics allow.

## 6. Combining Versioned Updates with Transactions

A single `UPDATE` statement is an atomic update unit at the DBMS level. However, if a business operation must **both update a product and write an audit log**, both SQL statements must run inside the **same JDBC transaction**.

Abbreviated example (assuming `dataSource`, `productId`, `expectedVersion`, and `price` are pre-validated):

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        int changed;
        try (PreparedStatement update = connection.prepareStatement(
                "UPDATE products "
              + "SET price = ?, version = version + 1 "
              + "WHERE id = ? AND version = ?")) {
            update.setBigDecimal(1, price);
            update.setLong(2, productId);
            update.setLong(3, expectedVersion);
            changed = update.executeUpdate();
        }

        if (changed == 0) {
            connection.rollback();
            return false; // Conflict / not found.
        }
        if (changed != 1) {
            throw new SQLException("Unexpected updated row count: " + changed);
        }

        try (PreparedStatement audit = connection.prepareStatement(
                "INSERT INTO price_audit (product_id, new_price) "
              + "VALUES (?, ?)")) {
            audit.setLong(1, productId);
            audit.setBigDecimal(2, price);
            audit.executeUpdate();
        }

        connection.commit();
        return true;
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
```

This is an **illustrative method body**, not a standalone compilable Java class. It assumes `price_audit` exists and the variables are passed into the method with the right types. The `changed == 0` branch returns a not-applied outcome; `changed > 1` is treated as an abnormal error rather than conflated with a conflict.

If the audit insert fails, the `catch` block rolls back both the price update and the audit log. If the version had already changed, no audit row should be written for an update that never succeeded. `commit` is called only after all required SQL statements finish.

Never hold a transaction open while waiting for a user to type a price: read data, release the connection, let the user edit, and open a new transaction solely for the actual write. When an operation also invokes an external API, atomicity across systems cannot be achieved with JDBC alone; additional designs (such as transactional outbox and idempotency) are required.

## 7. Handling Conflicts and Retry Policies

**A version conflict is a normal business outcome**, not necessarily a system error. When `executeUpdate() == 0`, the application can:

- **Notify and reload:** display the latest version so the user can review before saving again. Suitable for editing text, prices, and critical fields.
- **Controlled merge:** if users edited independent fields, compare the latest state with the old snapshot and let the user decide how to merge. Always re-update using the **new version**, never dropping the `version` condition.
- **Bounded retry:** only when business rules allow recomputing on fresh data (e.g., a conditional increment) and the operation is safe to repeat. Bound the retry count and use a strategy to avoid continuous contention.

**Never** resolve a conflict by dropping `AND version = ?` and issuing an unconditional `UPDATE`. Doing so reintroduces the exact lost-update bug versions are meant to prevent.

For example, if an API receives a request setting a specific new price, after a conflict ask the user whether they still want to apply that price on top of the latest data. Automatically loading the latest version and blindly reapplying the old price can erase someone else's valid edit. By contrast, an event-driven increment `stock = stock + ?` carrying a unique event ID can be designed to retry safely, provided duplicate processing of the same event is prevented.

`SQLException` errors such as connection drops, deadlocks, or serialization failures **differ** from a `0`-row result. If an error occurs during `commit`, it may be unknown whether the transaction was finalized; retrying unconditionally can cause duplicate effects. For operations involving money, inventory, or side effects, pair request identifiers with idempotency checks before retrying.

In HTTP, an API can return `409 Conflict` for a resource version conflict or `412 Precondition Failed` when using preconditions such as `If-Match`. The exact encoding must remain consistent with the API contract; `404 Not Found` fits only once the system determines the resource does not exist per its policy.

## 8. Comparison with Other Approaches

| Control Mechanism | Characteristics | When to Consider |
| --- | --- | --- |
| **Optimistic locking via `version`** | Holds no DB locks while users edit; conflicts are detected at write time. | Read-heavy, write-light workloads where conflicts are infrequent. |
| **Pessimistic locking** such as `SELECT ... FOR UPDATE` | Locks are held inside the transaction; contending transactions wait. | When an immediate lock inside a short transaction is needed on highly contended resources. |
| **Atomic conditional update** | `UPDATE SET count = count + 1 WHERE ...`; DB applies conditional change without necessarily reading first. | Increments/decrements or simple conditions not needing an earlier snapshot. |
| **Comparing `updated_at`** | Can detect changes if precision is high enough and every writer updates it. | Only when precision, clock rules, and all write paths are strictly controlled. |

`updated_at` is not always a good substitute for `version`. Two updates can share the same timestamp due to column precision, or diverge due to clock skew between application servers and the DBMS. An integer version counter incremented by the DB within `UPDATE` avoids these time-comparison pitfalls.

No single technique fits every domain. For instance, allocating very scarce tickets can use `UPDATE ... WHERE available > 0` directly. When an update decision depends on **a set of fields read earlier**, a `version` condition detects stale data. When multiple rows must change atomically together, transactions remain essential.

## 9. Relation to Auto-Generated Primary Keys

In the CRUD and Generated Keys chapter, distinguish:

- **Primary key `id`:** identifies the row; may be DBMS-generated on `INSERT` and retrieved via `Statement.RETURN_GENERATED_KEYS` when supported by the driver.
- **Version column `version`:** not a new ID and not a value returned by `getGeneratedKeys()`; it changes with every controlled update.

Example when the DBMS auto-generates `id`:

```java
String insert = "INSERT INTO products (name, price, version) "
              + "VALUES (?, ?, 0)";
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             insert, java.sql.Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "Study Desk");
    ps.setBigDecimal(2, new java.math.BigDecimal("450.00"));
    ps.executeUpdate();

    try (ResultSet generated = ps.getGeneratedKeys()) {
        if (generated.next()) {
            long newId = generated.getLong(1);
            // The new row starts with version 0 per the INSERT statement.
            System.out.println("New ID: " + newId);
        }
    }
}
```

This snippet **assumes** `id` is configured to auto-generate in your DBMS's dialect. The SQL schema in section 2 declared `id` as `PRIMARY KEY` without an auto-generation clause; using that exact schema without adding key generation would cause an `INSERT` omitting `id` to fail. `RETURN_GENERATED_KEYS` support and key-retrieval behavior also depend on the driver.

Once the product is created, update requests use `id` to locate the row and `version` to guard against concurrent overwrites.

## 10. Testing Conflicts and Common Implementation Mistakes

Test at least these scenarios on your real DBMS and driver:

| Scenario | Expected Outcome |
| --- | --- |
| Client reads `version=3`, updates with `expectedVersion=3`. | One row modified; version becomes `4`. |
| Two clients read `version=3`; client A updates first. | A updates `1` row; B using version `3` updates `0` rows. |
| Update with nonexistent ID. | `0` rows; do not misclassify as guaranteed version conflict. |
| New data violates `CHECK (price >= 0)` or column type. | DBMS rejects and raises SQL error; do not confuse with `0` rows from version mismatch. |
| Background job updates price without bumping version. | Tests should catch this convention breach; stale updates can overwrite the job. |
| Multiple SQL statements in one transaction; second fails. | Full rollback; no partial product update remains. |
| Another transaction updates version right before client saves. | Check and write inside the same `UPDATE` prevent lost update. |

Typical pitfalls:

1. **Checking version in Java first, then updating unconditionally:** leaves a gap between `SELECT` and `UPDATE`.
2. **Setting `version = ?` with a client-incremented value:** easy to forget incrementing or let clients submit wrong versions; let the DB increment from the current value.
3. **Incrementing version in only one API:** other write paths break the contract's integrity.
4. **Treating `0` rows as a `SQLException`:** condition conflicts are valid outcomes; keep them separate from DB errors.
5. **Retrying forever or retrying with a stale snapshot:** causes endless contention or overwrites another user's intent.
6. **Holding transactions open while waiting for user edits:** ties up connections and locks; optimistic locking exists specifically to avoid this.
7. **Assuming version satisfies all business rules:** DB constraints, `WHERE` conditions, and multi-step transactions are still necessary.

## 11. Practice Exercise

**Scenario:** table `orders(id, status, total_amount, version)` contains order `id=81`, `status='PENDING'`, `total_amount=250.00`, and `version=5`. Two staff members open the order at the same time.

1. Write SQL to change `status` to `'APPROVED'`, only if the order is still `'PENDING'` and version is still `5`. The SQL must increment `version` on a successful update.
2. If staff member A confirms first, what does `executeUpdate()` return for staff member B (still sending version `5`)?
3. If `UPDATE` returns `0`, how would you distinguish "order deleted," "version changed," and "status no longer PENDING"? Why does a follow-up query only reflect state at the instant it runs?
4. If approving an order must also insert an `order_audit` row, what JDBC operations must be added to make both steps atomic?

**Reference Answer:**

```sql
UPDATE orders
SET status = 'APPROVED',
    version = version + 1
WHERE id = ?
  AND version = ?
  AND status = 'PENDING';
```

With parameters `id=81` and `version=5`, staff member A succeeds and advances version to `6`. B's request with version `5` updates `0` rows. Re-reading `id, version, status` helps classify the reason, though it does not turn that read into an immutable snapshot. If the audit log must succeed alongside the order update, open a transaction with `setAutoCommit(false)`, verify the updated row count, run `INSERT audit`, and `commit`; on error, `rollback`, closing resources with `try-with-resources`.

**Takeaway:** Designing version-based updates always follows **read version → send expectedVersion → `UPDATE ... WHERE id = ? AND version = ?` → increment version in the same UPDATE → check affected row count**. This mechanism lets JDBC applications detect requests based on stale data, reduces lost updates, and reports conflicts clearly without keeping transactions open while users edit.
