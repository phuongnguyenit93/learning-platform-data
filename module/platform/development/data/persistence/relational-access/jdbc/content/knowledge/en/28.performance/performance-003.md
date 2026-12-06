# Reducing Round-Trips with Appropriate Queries and Batching in JDBC

When a Java application accesses a relational database using **JDBC**, processing time depends on more than how fast SQL runs on the server. Each time the application requests data, part of the cost can come from sending commands over the network, waiting for responses, parsing/executing SQL, converting data, and managing resources. In particular, loops executing hundreds of individual `SELECT` or `INSERT` statements readily inflate latency even when every statement is very simple.

In the **Performance** chapter, this lesson focuses on **reducing round-trips between the application and the database by choosing appropriate queries and batching**. We will identify N+1 queries, use `JOIN`/`GROUP BY` and key-grouped queries, distinguish set-based SQL from `PreparedStatement.addBatch()`/`executeBatch()`, tune batch size, manage transactions, handle errors, and measure actual impact. All examples use standard JDBC APIs such as `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`.

**Core point:** reducing the **number of JDBC calls** does not always equal reducing **network round-trips**, and reducing network trips does not automatically make the system faster. The final result also depends on how the driver transmits batches, the database's SQL optimizer, returned data volume, locking, transactions, and concurrent load.

## 1. Why Are Many Small Round-Trips Often Expensive?

Imagine a service returning 100 customers along with each customer's order count. If it reads the customer list first and then runs a separate count query for each customer, the service may issue:

```text
1 SELECT customers
  ├─ 1 SELECT COUNT(*) for customer A
  ├─ 1 SELECT COUNT(*) for customer B
  ├─ ...
  └─ 1 SELECT COUNT(*) for customer 100

Total: 1 + 100 = 101 SQL queries.
```

Even when most queries are simple, if the application waits for a response on each turn, transmission and coordination overhead can become substantial. An **approximate** mental model:

```text
T_total ≈ N_round_trips × RTT
        + T_database_execution
        + T_transfer_and_decode
        + T_application_processing
```

Where:

- `N_round_trips` is the **actual number of network round-trips**, not necessarily equal to the count of `executeQuery()` or `executeUpdate()` calls.
- `RTT` is a representative network round-trip latency; in practice it varies with load, connections, and transport mechanisms.
- `T_database_execution` covers SQL planning/execution, reads/writes, locking, and resource contention.
- `T_transfer_and_decode` depends on row count, column count, data types, and how the driver receives/decodes them.
- `T_application_processing` includes object mapping, business checks, GC, and other steps.

This model is **not an exact timing formula**: the driver may pipeline or combine commands, the server can work in parallel, and network and execution times may overlap. It only explains why optimizing from **101 queries down to 2 queries** can pay off when per-trip latency is significant.

However, if replacing 101 queries with one `JOIN` swells the result from 100 rows to millions of rows, transfer and memory costs can outweigh the RTT saved. Therefore, you must **optimize round-trips together with total work**.

## 2. Measure Before Changing: Queries, Network Trips, and Hold Time

Before optimizing, gather figures for the same request or business operation:

| Metric Group | What to Know | How to Observe |
| --- | --- | --- |
| JDBC operation count | How many `executeQuery()`, `executeUpdate()`, `executeBatch()`? | Instrument DAO, tracing, or an appropriate JDBC proxy |
| Network exchanges | How many requests/responses does the driver actually send/receive? | Driver metrics, network tracing, or database metrics if available |
| Per-SQL latency | Which statement has high p50/p95/p99? | DAO timers combined with database query statistics |
| `Connection` borrow/hold time | Is there pool waiting? How long do transactions hold connections? | `DataSource`/pool metrics and timers |
| Returned data | How many rows, how many bytes, any duplication from `JOIN`? | Row/volume counters, controlled logging |
| Database cost | Scans, indexes, sorts, lock waits, CPU, I/O | Execution plans and DBMS tools |
| Reliability | Timeouts, deadlocks, rollbacks, batch failures | SQLState, driver errors, transaction metrics |

**Do not treat `executeQuery()` duration alone as the complete measurement:** the driver may only return an initial cursor while fetch costs occur during `ResultSet.next()` calls. Also do not exclude `getConnection()` wait time from end-to-end request time if the user has to wait through that phase as well.

You can time a whole JDBC operation with `System.nanoTime()`:

```java
long started = System.nanoTime();
long rowCount = 0;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            rowCount++;
            // Read columns and map DTO here.
        }
    }
} finally {
    long elapsedNanos = System.nanoTime() - started;
    // Record elapsedNanos, rowCount, and a stable operation name
    // via metrics/logs; never log sensitive parameters.
}
```

The snippet assumes `connection` and `sql` are managed by an outer scope. When benchmarking, record iteration count, dataset, driver, DB version, pool configuration, warm-up duration, concurrency level, and percentile method. A single faster run does not prove an optimization helps in production.

## 3. Spotting N+1 Queries When Mapping Relational Data

Suppose we have two tables:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total DECIMAL(18, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

Goal: retrieve active customers along with each customer's **order count**.

An error-prone N+1 implementation (illustrative snippet, not a standalone program):

```java
List<Customer> customers = findActiveCustomers(connection);

for (Customer customer : customers) {
    // Each loop iteration runs another SELECT COUNT(*).
    long count = countOrdersByCustomerId(
            connection, customer.getId());
    customer.setOrderCount(count);
}
```

With `N` customers, this typically executes **1 + N SELECT queries**. The inner query may use an index very efficiently, yet the repeated overhead still scales linearly with `N`.

Warning signs:

- Logs/traces show dozens of identical SQL statements differing only in the `customer_id` parameter.
- Increasing the page size of customers from 20 to 200 causes query counts to rise nearly linearly.
- Database CPU may not be high, yet request latency climbs due to sequential waits.
- Moving `PreparedStatement` outside the loop cuts statement creation overhead, **but does not automatically eliminate** N executions/network submissions.

Take care to distinguish **N+1 caused by piecemeal data loading** from legitimate sequential business steps that cannot be combined. Only consolidate work that can be executed independently or shares the same data semantics.

## 4. Approach One: Consolidate into One `JOIN` and `GROUP BY` Query

If only order counts are needed, the database can aggregate them in a single query:

```sql
SELECT
    c.id,
    c.name,
    COUNT(o.id) AS order_count
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE c.status = ?
GROUP BY c.id, c.name
ORDER BY c.id;
```

Explanation:

1. `LEFT JOIN` retains customers who have no orders yet.
2. `COUNT(o.id)` returns `0` when there are no orders; using `COUNT(*)` with `LEFT JOIN` counts the unmatched customer row and can wrongly return `1`.
3. `GROUP BY c.id, c.name` collapses each customer to one output row. Selected columns must satisfy the grouping rules of your DB.
4. `ORDER BY` ensures stable ordering if required by the app; it can also add sorting cost.
5. An index on `orders(customer_id)` is usually worth considering; actual benefit must be verified via the execution plan.

DAO example:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.Map;

public final class CustomerSummaryDao {
    private final DataSource dataSource;

    public CustomerSummaryDao(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Map<Long, Long> countOrdersForActiveCustomers()
            throws SQLException {

        String sql =
                "SELECT c.id, COUNT(o.id) AS order_count " +
                "FROM customers c " +
                "LEFT JOIN orders o ON o.customer_id = c.id " +
                "WHERE c.status = ? " +
                "GROUP BY c.id " +
                "ORDER BY c.id";

        Map<Long, Long> counts = new LinkedHashMap<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setString(1, "ACTIVE");

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    counts.put(
                            rs.getLong("id"),
                            rs.getLong("order_count"));
                }
            }
        }
        return counts;
    }
}
```

The Java code only selects `id` and `COUNT`, so `GROUP BY c.id` matches all non-aggregated columns in `SELECT`; there is no need to rely on a specific DB's functional-dependency rules. The full SQL example at the start of this section also selects `name` and therefore groups by both `c.id` and `c.name`.

**A single query is not guaranteed to be optimal.** If the customer set is huge, the query still has to group millions of orders, transfer large results, and possibly perform sort/hash aggregation. Combine filtering, pagination, and indexing suited to the workload.

### When Total Amount Is Also Needed

You can add:

```sql
COALESCE(SUM(o.total), 0) AS lifetime_total
```

With `LEFT JOIN`, customers with no orders have `SUM(o.total) = NULL`, so `COALESCE` returns `0`. Still, verify the SQL numeric type and Java `BigDecimal` handling; avoid casting money to `double`.

## 5. Approach Two: Bulk Query by Key List

It is not always convenient to combine parent data and all child details into one `JOIN`. You can use two steps:

1. Query **one page of customers**.
2. Collect the page's IDs and query order counts for **all those IDs in one or a few SQL statements**.

Example SQL for three customers:

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE customer_id IN (?, ?, ?)
GROUP BY customer_id;
```

Unlike N+1, query count depends on the **number of ID batches** rather than the number of IDs. If each batch holds up to 200 IDs and there are 450 unique customers, roughly **3 count queries** are needed instead of 450.

Java 8+ implementation example; IDs pass through placeholders rather than being concatenated directly into the SQL string:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class BulkOrderCountDao {
    private static final int IDS_PER_QUERY = 200;

    private final DataSource dataSource;

    public BulkOrderCountDao(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public Map<Long, Long> countForCustomers(List<Long> customerIds)
            throws SQLException {

        Objects.requireNonNull(customerIds, "customerIds");

        // Deduplicate to avoid sending useless duplicate placeholders.
        LinkedHashSet<Long> distinct = new LinkedHashSet<>();
        for (Long id : customerIds) {
            distinct.add(Objects.requireNonNull(id, "customer ID"));
        }

        List<Long> ids = new ArrayList<>(distinct);
        Map<Long, Long> counts = new LinkedHashMap<>();
        for (Long id : ids) {
            counts.put(id, 0L); // Customers without orders still receive 0.
        }
        if (ids.isEmpty()) {
            return counts;
        }

        try (Connection connection = dataSource.getConnection()) {
            for (int from = 0; from < ids.size();
                    from += IDS_PER_QUERY) {

                int to = Math.min(from + IDS_PER_QUERY, ids.size());
                int size = to - from;

                String placeholders = String.join(
                        ", ", Collections.nCopies(size, "?"));

                String sql =
                        "SELECT customer_id, COUNT(*) AS order_count " +
                        "FROM orders WHERE customer_id IN (" +
                        placeholders + ") GROUP BY customer_id";

                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {

                    for (int j = from; j < to; j++) {
                        statement.setLong(
                                j - from + 1, ids.get(j));
                    }

                    try (ResultSet rs = statement.executeQuery()) {
                        while (rs.next()) {
                            counts.put(
                                    rs.getLong("customer_id"),
                                    rs.getLong("order_count"));
                        }
                    }
                }
            }
        }

        return counts;
    }
}
```

**Important details:**

- `Collections.nCopies(size, "?")` generates the exact number of placeholders without concatenating ID **values** into the SQL. Table and column names in the SQL are constants controlled by the application.
- `LinkedHashSet` removes duplicate IDs to shrink sent parameters while preserving insertion order. `LinkedHashMap` ensures results include IDs with zero orders, defaulting to `0`.
- An empty list **does not build `IN ()`**, which is not uniformly supported across databases.
- `IDS_PER_QUERY = 200` is only an example. Maximum bind parameters and `IN`-list limits vary across databases, drivers, and SQL statement forms. Choose a value based on your product, actual limits, and measurements.
- The query batches execute on the same connection in this example. If the application requires a **consistent snapshot** across batches, manage transaction/isolation appropriately; simply reusing one `Connection` in auto-commit mode does not guarantee every query sees the same snapshot.
- Even with 3 SQL statements for 450 IDs, the actual network round-trips may differ due to driver protocol behavior. Do not rely on SQL statement count as the sole metric.

### `IN` Is Not the Only Option

For large key lists, other strategies may fit better: joining with a temporary table, loading keys into a staging table, table-valued parameters, array binding, or DB-specific bulk mechanisms. These techniques are not portable across DBMSs and carry their own setup costs. Compare on realistic data volumes instead of endlessly expanding `IN` lists.

## 6. Watch Out for `JOIN` Row Multiplication and Mis-Scoped Pagination

Reducing queries via `JOIN` can introduce a new issue: **result row duplication**.

Suppose a customer has 2 orders and 3 addresses. Joining both one-to-many relationships together:

```sql
SELECT c.id, o.id AS order_id, a.id AS address_id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
LEFT JOIN addresses a ON a.customer_id = c.id
WHERE c.id = ?;
```

The result can produce **2 × 3 = 6 rows** for a single customer. Summing `o.total` directly over this joined set counts every order three times. That is **not** a valid N+1 optimization if it yields wrong answers.

Options:

- **Pre-aggregate** each child set by `customer_id` in a query or subquery before joining.
- Query the parent once, then **bulk load** orders and addresses via **two queries** keyed by the parent IDs.
- If mapping multiple relationships from a join is truly needed, use an identity map and ID sets to **avoid duplicate child objects**, while still accounting for the network cost of multiplied rows.
- If only `COUNT` or `SUM` is required, prefer aggregating directly in SQL rather than pulling all detail rows into Java.

**Pagination is a frequent trap:** applying `LIMIT`/`FETCH FIRST` directly to joined parent–child rows can slice through a customer's child rows or return fewer customers than requested. A reliable approach is to **select the page of parent customers first**, then bulk load child records for that exact page. Pagination syntax (`LIMIT`, `OFFSET`, `FETCH FIRST`, or keyset pagination) varies across DBMSs.

An application requirement for "20 customers per page" must paginate **20 customers**, not 20 physical rows of a join.

## 7. Move Transformations into One SQL Statement Instead of Read–Compute–Write

A common round-trip waste:

```text
SELECT available FROM inventory WHERE product_id = ?
       ↓
Java: newAvailable = available - quantity
       ↓
UPDATE inventory SET available = ? WHERE product_id = ?
```

This requires a read followed by a write and is also vulnerable to **lost updates** when concurrent transactions compute from the same stale quantity.

Replace it with an explicit conditional SQL update:

```sql
UPDATE inventory
SET available = available - ?
WHERE product_id = ? AND available >= ?;
```

Java example:

```java
public boolean reserve(
        Connection connection, long productId, int quantity)
        throws SQLException {

    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    String sql =
            "UPDATE inventory SET available = available - ? " +
            "WHERE product_id = ? AND available >= ?";

    try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

        statement.setInt(1, quantity);
        statement.setLong(2, productId);
        statement.setInt(3, quantity);

        int updated = statement.executeUpdate();
        if (updated > 1) {
            throw new SQLException(
                    "Expected at most one inventory row, got " + updated);
        }
        return updated == 1;
    }
}
```

The sample method lives in a DAO accepting a `Connection` owned by the caller. It needs only **one write SQL statement**, and the stock condition is enforced by the server at execution time. `false` may mean the product does not exist **or lacks sufficient stock**; if business logic must distinguish them, design an explicit result contract.

Techniques like conditional `UPDATE ... SET value = value + ?` or `DELETE ... WHERE ...` often reduce SQL count **and** express business invariants clearly. Still, locks, isolation levels, and other constraints must be evaluated if the operation touches multiple rows or tables.

## 8. What Do `PreparedStatement.addBatch()` and `executeBatch()` Solve?

When writing many rows, JDBC lets you queue multiple parameter sets onto one statement and execute them as a **batch**:

```text
Individual approach:
  set params #1 → executeUpdate()
  set params #2 → executeUpdate()
  ...
  set params #100 → executeUpdate()

Batch approach:
  set params #1 → addBatch()
  set params #2 → addBatch()
  ...
  set params #100 → addBatch()
  executeBatch()
```

Key API elements:

| Method / Constant | Role | What Not to Assume |
| --- | --- | --- |
| `PreparedStatement.addBatch()` | Queues a parameter set for the prepared statement | Does not mean the row has been written to the database yet |
| `PreparedStatement.executeBatch()` | Submits the queued command sets for execution | Does not guarantee an atomic transaction or a single network trip |
| `PreparedStatement.clearBatch()` | Clears currently accumulated batch commands | Does not undo commands already executed |
| `BatchUpdateException.getUpdateCounts()` | Update counts for batch elements reported by the driver | Does not always tell you every single element that ran on error |
| `Statement.SUCCESS_NO_INFO` | Succeeded, but affected row count is unknown | Must not be treated as a failure |
| `Statement.EXECUTE_FAILED` | An element failed when the driver reports per-item results this way | Does not automatically roll back all other elements |

`executeBatch()` often offers a chance to cut round-trips and overhead compared to per-item `executeUpdate()`, but **actual reduction depends on the driver and settings**: the driver may rewrite batches into multi-row `INSERT`s, pipeline commands, send multiple requests, or retain several exchanges.

**Batch updates are not a standard mechanism for combining multiple `SELECT` statements to retrieve multiple independent `ResultSet`s.** `executeBatch()` is built for update statements and returns update counts; to read N customers, use `JOIN`, aggregate queries, `IN`/bulk loading, or DB-specific APIs where appropriate.

## 9. Practical Example: Batch-Inserting Audit Events in One Transaction

Suppose the application needs to record many audit events after an import. Simple table:

```sql
CREATE TABLE order_audit (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    event_type VARCHAR(40) NOT NULL
);
```

The key-generation syntax `GENERATED ALWAYS AS IDENTITY` may require adjustment by DBMS and version; the Java code below **does not retrieve generated IDs**. Use a transactional table and data types appropriate for your real DB.

Java 8+ example using a `DataSource`, one `Connection`, a reused `PreparedStatement`, and flushing batches of 200 events:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;

public final class AuditBatchDao {
    private static final int BATCH_SIZE = 200;
    private final DataSource dataSource;

    public AuditBatchDao(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void insertAll(List<AuditEvent> events) throws SQLException {
        Objects.requireNonNull(events, "events");
        if (events.isEmpty()) {
            return;
        }

        String sql =
                "INSERT INTO order_audit (order_id, event_type) " +
                "VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();

            // This DAO owns its transaction; it does not participate
            // in an externally managed transaction.
            if (!originalAutoCommit) {
                throw new SQLException(
                        "Expected autoCommit=true at DAO transaction boundary");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {

                    int queued = 0;

                    for (AuditEvent event : events) {
                        Objects.requireNonNull(event, "event");
                        Objects.requireNonNull(
                                event.type, "event type");

                        statement.setLong(1, event.orderId);
                        statement.setString(2, event.type);
                        statement.addBatch();
                        queued++;

                        if (queued == BATCH_SIZE) {
                            checkBatch(statement.executeBatch(), queued);
                            statement.clearBatch();
                            queued = 0;
                        }
                    }

                    if (queued > 0) {
                        checkBatch(statement.executeBatch(), queued);
                        statement.clearBatch();
                    }
                }

                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;

            } finally {
                // Do not unconditionally restore autoCommit to true if
                // rollback failed and transaction state is unknown.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException restoreFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(restoreFailure);
                        } else {
                            throw restoreFailure;
                        }
                    }
                }
            }
        }
    }

    private static void checkBatch(int[] counts, int queued)
            throws SQLException {
        if (counts.length != queued) {
            throw new SQLException("Unexpected batch update count length");
        }

        for (int count : counts) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new SQLException("One batch command failed");
            }
            // SUCCESS_NO_INFO (-2) is accepted:
            // succeeded, though affected row count is unknown.
        }
    }

    public static final class AuditEvent {
        public final long orderId;
        public final String type;

        public AuditEvent(long orderId, String type) {
            this.orderId = orderId;
            this.type = type;
        }
    }
}
```

Invocation example:

```java
List<AuditBatchDao.AuditEvent> events = Arrays.asList(
        new AuditBatchDao.AuditEvent(101L, "CREATED"),
        new AuditBatchDao.AuditEvent(102L, "PAID"),
        new AuditBatchDao.AuditEvent(103L, "SHIPPED"));

new AuditBatchDao(dataSource).insertAll(events);
```

The calling snippet requires importing `java.util.List` and `java.util.Arrays`, assuming `dataSource` is already configured. The DAO above demonstrates **standalone transaction management**; if a service manages a transaction spanning multiple DAOs, extract a helper accepting a `Connection` and let the service decide `commit()`/`rollback()` instead of having each DAO start its own transaction.

### What the Example Guarantees and What You Must Verify Yourself

- **Fewer `executeBatch()` calls:** 450 events produce flushes of size 200, 200, and 50. `addBatch()` only queues parameters; it does not count as 450 committed commands.
- **Bounded JDBC batch memory:** each flush holds at most 200 parameter sets on the JDBC side rather than buffering everything in one massive batch. The input `events` list itself can still be large; streaming inputs may require paging or an iterator with a clear contract.
- **Explicit transaction:** all three `executeBatch()` calls share one connection and only `commit()` after all succeed. On `SQLException`, the code attempts to roll back all uncommitted changes.
- **`clearBatch()` after flush:** prevents the next batch from re-carrying already-executed commands; it is not a rollback operation.
- **Update counts:** on the success path, JDBC returns a per-command count array; `SUCCESS_NO_INFO` can still represent success. If business logic requires **exactly one row per UPDATE**, `SUCCESS_NO_INFO` does not provide sufficient proof and requires another approach or post-condition verification.
- **Driver capability:** check `DatabaseMetaData.supportsBatchUpdates()` and run integration tests; `true` metadata does not prove every batch on every table has identical performance or count values.
- **Rollback failure:** if `rollback()` fails, `setAutoCommit(true)` is not called unconditionally because doing so might commit an open transaction. The pool needs a mechanism to discard connections in unknown state; `close()` on a pool proxy is not by itself proof the physical connection was evicted.
- **Commit/restore failure:** an `SQLException` after the server commits can leave the business outcome **uncertain**. Do not retry all events solely because the client received an exception unless idempotency or reconciliation is in place.

A large batch does not mean a transaction must be overly large. If business rules allow **partial commits**, you can split into smaller transactions and track checkpoints; however, that is a **change in business semantics**, not just tuning `BATCH_SIZE`. If all-or-nothing is required, the flushes in the example must remain in the same transaction as written.

## 10. Conditional `UPDATE` Batches: Do Not Ignore Row Counts

Consider:

```sql
UPDATE inventory
SET available = available - ?
WHERE product_id = ? AND available >= ?;
```

Updating one product at a time, `executeUpdate()` returns `1` or `0` to indicate whether stock was reserved. When batching many such statements, results can include:

```text
1                    → typically one row updated
0                    → no matching row satisfied the condition
SUCCESS_NO_INFO (-2) → succeeded, row count unknown
EXECUTE_FAILED (-3)  → command failed (on driver paths that report it)
```

Therefore, **do not apply the same update-count policy to every batch type**:

- For the **audit INSERT** in section 9, the goal is inserting rows; `SUCCESS_NO_INFO` can be acceptable if the driver reports success and the transaction commits.
- For **inventory reservation**, the service must confirm whether each line succeeded. `SUCCESS_NO_INFO` cannot substitute for `1`. You can choose a different set-based SQL statement, require reliable counts from the driver, run conditional per-row updates within a transaction, or verify post-conditions before commit.
- For **idempotent** operations, `0` may sometimes be valid; for operations requiring the row to exist, `0` may be an error. The decision depends on the business contract.

If `executeBatch()` throws `BatchUpdateException`, `getUpdateCounts()` may contain only entries prior to the failure when the driver stops on error, or entries for subsequent elements if the driver continues. **Never assume none of the batch executed.** When atomicity is needed, roll back the transaction and check for rollback errors; if commit status is uncertain, reconcile or ensure idempotency before retrying.

## 11. Batch Size: Balance Cost and Risk, There Is No Magic Number

Batch size involves trade-offs:

| Very Small Batch | Moderate Batch | Overly Large Batch |
| --- | --- | --- |
| Many `executeBatch()` calls, high overhead | Balances transfer cost and memory | Fewer calls, but can consume excessive memory/packets |
| Easy to isolate failing items | Can verify per group | Errors harder to diagnose and recover |
| Transaction may stretch due to many network trips | Easy to measure per-batch latency | May lengthen lock duration or keep transactions open very long |
| Low per-call server pressure | Cuts overhead without spiking all load at once | Driver/server packet/parameter limits may be exceeded |

An experiment might compare values such as **20, 100, 200, 500, and 1,000** items per batch — these are merely measurement points, not universal recommendations.

Factors that shift the optimal size:

1. **Row width:** a batch with long strings or LOBs uses far more memory and bandwidth than a batch of two integers.
2. **Driver and rewriting:** some drivers optimize into multi-value `INSERT`s or pipeline commands; others still send individual statements.
3. **Database/protocol limits:** maximum bind parameters, packet size, transaction logs, lock durations, row limits.
4. **Network:** high RTT makes reducing round-trips more valuable, though transferring one huge payload still takes significant time.
5. **Atomicity requirements:** a single transaction spanning hundreds of thousands of operations can hold resources too long even if flushed in small groups.
6. **Error handling and retryability:** large batches complicate determining what ran, reconciling, and retrying.
7. **Concurrent load:** a faster single-threaded batch does not automatically raise total database throughput when multiple writers contend.

Tuning batch size is a **measurement under representative load**, not a rule that "bigger batches are always faster". Track throughput, p95/p99, flush counts, memory, connection hold time, lock waits, and errors.

### Batching and Prepared Statement Caching

Reusing **the same `PreparedStatement` across a batch** typically avoids allocating new statement objects on every loop iteration in Java. Some drivers or connection pools provide prepared statement caching, but do not assume it is enabled or equivalent to `addBatch()`.

Preparing a statement once outside a loop while still calling `executeUpdate()` per item saves **client-side statement preparation**, yet can still incur **N executions**. Batching addresses a different layer: giving the driver an opportunity to group or coordinate executing multiple parameter sets.

## 12. When Should You Prefer Set-Based SQL Over JDBC Batching?

If many rows can be handled by a **single SQL condition or expression**, set-based DML is often worth trying first.

For example, instead of querying expired orders and updating each row individually:

```text
SELECT id FROM orders WHERE status = 'PENDING' AND expires_at < ?
UPDATE orders SET status = 'EXPIRED' WHERE id = ?
UPDATE orders SET status = 'EXPIRED' WHERE id = ?
...
```

You can write:

```sql
UPDATE orders
SET status = 'EXPIRED'
WHERE status = 'PENDING' AND expires_at < ?;
```

This is a **set-based** SQL statement, not a `PreparedStatement` batch of multiple commands. Its potential advantages:

- Eliminates the initial ID read and a series of separate updates.
- The database can optimize scanning/filtering with a suitable index.
- The `WHERE` predicate is checked at write time, avoiding stale ID sets in Java.
- `executeUpdate()` returns the total affected row count, useful for business metrics.

However, note the caveats:

- If every row needs a **different** computed value, a simple `UPDATE` may not suffice; use batching, `CASE`, joining with a staging table, or DB bulk features.
- A single set-based statement touching too many rows can hold locks for a long time, generate massive logs, and spike load. Consider chunking by key range or time window if business rules permit.
- With triggers, cascades, or complex rules, one large statement is not automatically lighter than smaller commands.
- The SQL returns a **total** row count, not per-ID details if individual row outcomes matter.

A practical classification:

| Need | Approach Usually Worth Testing |
| --- | --- |
| One condition applies to many rows | A set-based `UPDATE/DELETE ... WHERE ...` statement |
| Aggregating or counting many rows | `GROUP BY`, aggregates, pre-aggregation |
| Querying the same shape for many IDs | Chunked `IN`, bulk load, or joining with a staging table |
| Many `INSERT`s with the same structure | `PreparedStatement.addBatch()/executeBatch()` |
| Many `UPDATE`s with distinct parameter sets | JDBC batch if update counts/atomicity fit |
| Multiple operations requiring sequential decisions | Transaction and conditional SQL; do not force batching if it breaks rules |

## 13. Do Not Cut Round-Trips by Transferring Too Much Data

"Optimizations" that can backfire:

### Using `SELECT *` to Fetch Unused Data

```sql
SELECT *
FROM orders
WHERE customer_id = ?;
```

If the caller only needs `id` and `status`, select just those two columns instead of LOBs, long descriptions, and unneeded metadata. Fewer queries with far more bytes can still be slower.

### Cramming Every Relationship into One `JOIN`

Joining multiple 1-to-N relationships can cause **row multiplication**. If an order has 50 items and 10 shipment events, a direct join can produce 500 rows for the same order. Two bulk queries on the two child sets can be lighter than one bloated query.

### Using `IN` with Tens of Thousands of Parameters

This can exceed bind limits, increase parse/plan cost, or generate long SQL strings that cache poorly. Page IDs, use reasonable batch sizes, staging/table-valued parameters, or DB bulk mechanisms when justified.

### Failing to Paginate Results

A `SELECT` returning millions of rows can consume huge JVM heap, hold the `ResultSet`/connection for a long time, and starve the pool. Paginate at the business-entity level (e.g., customers before joining orders) or stream in a controlled way.

### Confusing `setFetchSize()` with JDBC Write Batching

`Statement.setFetchSize(int)` is a **hint for how many rows the driver should fetch per round-trip** for a `ResultSet`; it is not `PreparedStatement.addBatch()` and does not guarantee the driver reduces network trips. Some drivers require specific transaction/cursor settings to fetch in batches, while others ignore the hint.

When processing large results, check `ResultSet` type, fetch size, cursor behavior, `autoCommit`, and iteration latency during `next()`; do not assume `setFetchSize(500)` implies only one network round-trip for 500 rows.

## 14. Transactions, Connection Pools, and Time Limits

Round-trip optimization cannot be separated from connection management:

- **One connection per transaction:** all SQL statements belonging to an atomic business unit must use the same `Connection`. Never open a new connection per row inside a loop.
- **Do not hold connections too long:** acquire the connection right before SQL work and close/return it to the pool once done. Avoid calling external network APIs or waiting for user interaction while holding a connection unless truly required.
- **Flushing a batch is not committing:** `executeBatch()` sends commands for execution, while the transaction remains open when `autoCommit=false`. This allows rolling back earlier batches within the same transaction.
- **Commit on business boundaries:** do not split transactions just to look better in a benchmark. Committing per batch changes semantics if "all or nothing" is required.
- **Set time limits:** a huge batch or query can exceed timeouts and hold locks and resources too long. Apply consistent request deadlines per operation, inspect `setQueryTimeout()`, server limits, and pool policies, without treating query cancellation as proof of rollback.
- **Connection errors after writes:** if the network drops right after `INSERT`/`COMMIT`, the client may not know whether the server persisted the work. Never blindly replay batches without idempotency or reconciliation.
- **Restore connection state:** if you manually change `autoCommit` or isolation, finish the transaction with `commit()`/`rollback()` before restoring. If rollback fails, the connection may be unsafe to reuse.

A larger connection pool does not fix N+1 queries or missing indexes. If each request holds a connection across 100 small queries, the pool saturates easily and subsequent requests queue up to borrow connections even when database CPU is nowhere near its limit.

### Round-Trips and Concurrent Transactions

Two batches with identical row counts can show very different durations if concurrent transactions contend on the same rows or indexes. Every benchmark should also record **concurrency level**, lock waits, transaction aborts, and active/pending connections. An optimization that cuts RTT but lengthens lock holds can worsen **p99**.

## 15. Pitfalls When Reading Generated Keys and Batch Results

If a batch `INSERT` creates database-generated primary keys, you can request:

```java
PreparedStatement statement = connection.prepareStatement(
        "INSERT INTO customers (name) VALUES (?)",
        Statement.RETURN_GENERATED_KEYS);
```

After `executeBatch()`, `statement.getGeneratedKeys()` may supply generated keys depending on driver support and SQL form. However, **do not assume each input element receives exactly one corresponding key in input order** unless guaranteed by the driver. Rewriting a batch into a multi-row `INSERT` can change how keys and update counts are returned.

If business logic must map orders back to their generated `INSERT` IDs, test key count, ordering, and types on your **specific driver/database**, or choose pre-insert ID generation or SQL `RETURNING` syntax where appropriate. Never assign keys assuming "row i belongs to item i" without verification.

When a batch fails:

1. Catch `BatchUpdateException` if per-element details are needed.
2. Inspect `getUpdateCounts()` and `getNextException()`; updates prior to the failure may have succeeded.
3. Determine whether the transaction committed and attempt rollback if you own the transaction.
4. Do not blindly resubmit the **entire batch** by default.
5. Log operation name, item/batch count, SQLState/vendor code, but **never log sensitive parameters** into public logs.

Specifically, `Statement.SUCCESS_NO_INFO` means **success with unknown row count**; do not confuse it with `Statement.EXECUTE_FAILED`. If business rules depend on "exactly one row updated", verify driver update-count availability and design an alternative if needed.

## 16. Evaluation Scenario: From N+1 to Aggregate Queries, From Single Commands to Batches

Suppose an endpoint displays 120 customers and receives 500 audit events to write. Initial implementation:

```text
Read customers:              1 SELECT
Count orders per customer: 120 SELECT
Insert audit per event:    500 INSERT/executeUpdate
-----------------------------------------------
Total SQL commands run:    621
```

An alternative design:

```text
Read customers & counts:     1 SELECT JOIN/GROUP BY
Insert audits in 200s:       3 executeBatch calls
-----------------------------------------------
Total execution calls:       4
```

**This counts Java-layer calls, not actual network round-trips.** Three `executeBatch()` calls may still turn into multiple network requests inside the driver; an aggregate query may do more DB work than a simple `SELECT`; and if writing audits and reading data use separate transactions, verify business boundaries.

Worthwhile benchmark steps:

1. Use the same test data at 120, 1,200, and 12,000 customers; evaluate whether the aggregate query still scales well.
2. For audits, compare row-by-row `executeUpdate()` against batch sizes of 20, 100, 200, and 500.
3. Measure **request completion time, throughput, and p95/p99**, query counts, network RTT, returned bytes, DB CPU/IO, and lock waits.
4. Run under concurrent load and varying pool `active/idle/pending` states.
5. Inject a duplicate-key failure mid-batch and confirm the transaction rolls back properly.
6. Test operations returning `SUCCESS_NO_INFO` and check whether business decisions depend on exact row counts.
7. Record driver/version and batch-rewrite settings (if any); do not extrapolate conclusions to another database by guessing.

A change should only count as an improvement when it preserves **the same semantics and correctness** without pushing memory, DB load, or error rates beyond acceptable bounds.

## 17. Decision Checklist

| Question | Practical Action |
| --- | --- |
| Is there an N+1 query pattern? | Trace per request; count queries and differing parameters |
| Can a single aggregate work? | `GROUP BY`/`COUNT`/`SUM`; check indexes and execution plan |
| Does `JOIN` multiply rows? | Check 1-to-N relationships; pre-aggregate or bulk load by key set |
| Need to fetch data for many IDs? | Use chunked `IN` or join with staging; never concatenate values into SQL |
| Do many rows share one update expression? | Prefer set-based DML `UPDATE/DELETE ... WHERE ...` where suitable |
| Multiple parameter sets for the same SQL structure? | Use `PreparedStatement.addBatch()/executeBatch()`; measure batch size |
| Do individual item results matter? | Inspect update counts, `SUCCESS_NO_INFO`, generated keys, and rollback behavior |
| Does the business require atomicity? | Keep batches in the same transaction; roll back everything on failure |
| Are results or payloads too large? | Use projection, parent-level pagination, verified streaming/fetch size |
| Did latency actually drop? | Measure p95/p99, throughput, bytes, DB work, locks, and pool under real load |
| Is there duplicate-write risk on retry? | Use idempotency, reconciliation, and preserve original error on uncertain commit/batch |
| Does the driver support the needed optimization? | Check documentation and run integration tests on the exact version |

### Practice Exercises

1. Create `customers` and `orders` as in section 3, seeding at least 100 customers and several orders per customer.
2. Implement the N+1 version: query the customer list then count orders per customer. Record `executeQuery()` count and end-to-end time.
3. Implement the `LEFT JOIN + GROUP BY` version and compare results against N+1, especially customers **with zero orders**.
4. Implement the chunked `IN` query version for a page of customers. Test empty lists, duplicate IDs, and sizes exceeding one chunk.
5. Implement an audit DAO inserting one row at a time, then refactor to `addBatch()/executeBatch()` with batch sizes 20, 100, and 200.
6. Insert a constraint-violating value mid-batch, inspect `BatchUpdateException`, and verify rollback on a real database.
7. Switch to a set-based `UPDATE` for a group of orders and compare command counts with per-ID batch updates.
8. Measure p95/p99 and DB load at least at two concurrency levels. Demonstrate a case where command count drops yet latency **does not decrease** due to huge `JOIN` output or lock waits.

### Self-Check Questions

- Does dropping from 100 `executeUpdate()` calls to one `executeBatch()` guarantee exactly one network round-trip?
- Why can `COUNT(*)` over a `LEFT JOIN` give wrong counts for customers without orders?
- Why does reusing a `PreparedStatement` inside a loop still fail to eliminate N+1 queries?
- When are two bulk queries better than one large `JOIN`?
- Does `SUCCESS_NO_INFO` let you assert that exactly one row was `UPDATE`d?
- If `executeBatch()` fails at the 50th item, can you safely resend all 100 items as if nothing happened?
- When is a single `UPDATE ... WHERE ...` better than a `SELECT` followed by updates in Java?
- Why should you measure connection hold time and lock waits before raising `maximumPoolSize`?

## 18. Summary

1. **Prioritize eliminating N+1 queries** using `JOIN`/aggregates or key-set bulk loading, while checking row multiplication, parameter limits, and pagination.
2. **Use set-based SQL** when many rows share the same filter or update expression. It can reduce round-trips and enforce conditions at write time.
3. **Use JDBC batching for repeated parameter sets of the same DML.** `addBatch()` queues, `executeBatch()` submits; actual round-trip reduction depends on the driver.
4. **Tune batch size empirically.** Do not assume larger batches are always better; balance memory, timeouts, logs, locks, and error recovery.
5. **Preserve transaction integrity.** Flushing a batch is not committing; handle rollback and uncertain states on errors before retrying.
6. **Interpret update counts and generated keys accurately.** Never infer exact row counts from `SUCCESS_NO_INFO` or unguaranteed key ordering from batches.
7. **Measure the whole request and DB load.** An optimization worth keeping improves latency/throughput while staying business-correct and avoiding bottlenecks in connection pools, CPU, network, or locks.

**Conclusion:** in JDBC, reducing round-trips is most effective when **turning repeated small operations into set-based SQL or reasonably sized batches**, while retaining control over errors, transactions, and data volume. Do not optimize purely for raw Java call counts: verify result correctness and measure p95/p99, actual round-trips, database resources, and behavior under load.
