# Batching, fetch size, and optimizing round trips

When working with a relational database in Java 27, latency does not come solely from how fast SQL executes. An application also spends time on the **number of requests sent to the database**, **rows transferred back**, **records held in memory**, **transaction/connection hold time**, and **how the JDBC driver processes statements**.

Three techniques must be distinguished clearly:

1. **JDBC batching**: grouping multiple write operations—typically `INSERT`, `UPDATE`, or `DELETE`—and sending them for execution in a group using `addBatch` and `executeBatch`.
2. **Fetch size**: a hint to the JDBC driver indicating how many rows to retrieve from the database each time a `ResultSet` needs more data; this is a **hint**, not a query row limit.
3. **Reducing round trips**: replacing N+1 patterns with set-based queries, using conditional SQL and proper pagination, reusing `PreparedStatement`, and bounding communication per turn.

This lesson belongs to the **Database Access** chapter of the **Java 27 and Related Knowledge** module. Content follows current `java.sql` and `javax.sql` APIs in Java SE 27, without relying on superseded legacy JDBC idioms. Real transport characteristics must be verified against the **JDBC driver version + database management system (DBMS)** used by the application.

**Key principle:** batching and fetch size are two different mechanisms. Batching usually optimizes **writing multiple commands**, while fetch size tunes **reading many rows from a single ResultSet**. Neither mechanism fixes poorly written SQL or N+1 queries on its own.

## 1. Learning objectives

After this lesson, you can:

- Distinguish a logical SQL statement, a JDBC execution, a network round trip, and a transaction.
- Use `PreparedStatement.addBatch()`, `executeBatch()`, and `executeLargeBatch()` properly.
- Design chunked batches to control memory, driver limits, and transaction size.
- Interpret update counts, `Statement.SUCCESS_NO_INFO`, `Statement.EXECUTE_FAILED`, and `BatchUpdateException`.
- Combine batching with `setAutoCommit(false)`, `commit()`, and `rollback()` when atomicity is required.
- Use `Statement.setFetchSize` and `ResultSet.setFetchSize` as hints to optimize row retrieval.
- Explain how `fetchSize` differs from `setMaxRows`, SQL pagination, and bounding heap usage.
- Identify N+1 queries and convert them to `JOIN`, set-based queries, or appropriate batch-fetching.
- Evaluate costs across DB call counts, row counts, latency, transaction duration, heap, and connection pool resources.
- Prevent SQL injection via `?` parameters, manage JDBC lifecycles with `try`-with-resources, and know which behaviors depend on the driver.

## 2. Viewing database access costs accurately

### 2.1. Units often conflated

| Concept | Meaning | Key point to remember |
|---|---|---|
| SQL statement | A logical SQL command | One command can read/write many rows |
| JDBC execution | One call to `executeQuery`, `executeUpdate`, `executeBatch`, etc. | Not always equivalent to one network round trip |
| Network round trip | One request/response exchange over the network | Depends on protocol, driver, batching, fetch/cursors |
| Row | A single record in results or DML target | Many rows can be processed in one SQL statement |
| Transaction | Scope of changes with `commit`/`rollback` | Not identical to batch count |
| Connection | Communication session with the database | Typically managed via a connection pool |
| Fetch size | Hint on how many rows to fetch when more are needed | Not total rows returned by the query |
| Batch size | Number of items accumulated before `executeBatch` | Not the maximum row limit of a table |

Because drivers can merge or rewrite commands, never assert that **1000 commands in a batch definitely take strictly one network round trip**. Batching reduces overhead in many setups, yet actual request counts must be measured with driver/DB metrics or traces.

### 2.2. Simple latency mental model

If a database request incurs `L` units of round-trip time and the application waits sequentially across `N` turns, network latency is roughly:

~~~text
Sequential latency cost ≈ N × L
~~~

When operations are grouped into `K` batches and the driver actually reduces network chatter, latency can drop substantially. Total time, however, also includes parsing, planning, SQL execution, transaction logging, locks, index maintenance, and data transfer.

This is only a mental model, **not a JDBC benchmark formula**. The same batch size can perform differently across PostgreSQL, MySQL, Oracle Database, SQL Server, or across driver versions.

### 2.3. Two complementary optimization directions

~~~mermaid
flowchart TD
    A[Slow database access] --> B{Writing many records?}
    B -->|Yes| C[PreparedStatement batching and transactions]
    B -->|No| D{Reading many results?}
    D -->|Yes| E[Fetch size, row-by-row processing, SQL pagination]
    D -->|No| F{Too many small queries?}
    F -->|Yes| G[Fix N+1, JOINs, set-based queries]
    F -->|No| H[Measure SQL plan, indexes, locks, connection pool]
~~~

In practice, a single feature can suffer from all three simultaneously: N+1 reads, row-by-row writes, and loading the entire result into RAM. Each problem needs the right tool.

## 3. What is JDBC batching?

### 3.1. Running individual UPDATEs independently

~~~java
String sql = "UPDATE orders SET status = ? WHERE order_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (StatusChange change : changes) {
        ps.setString(1, change.status());
        ps.setLong(2, change.orderId());
        ps.executeUpdate(); // Executed individually each time.
    }
}
~~~

This snippet assumes `connection`, `changes`, and `StatusChange` are declared in scope. `PreparedStatement` avoids unsafe SQL string concatenation, yet still executes once per loop iteration.

With thousands of items, DB call overhead or round trips can become large. Batching allows parameter sets to be sent in groups.

### 3.2. Adding multiple parameter sets to one PreparedStatement

~~~java
String sql = "UPDATE orders SET status = ? WHERE order_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (StatusChange change : changes) {
        ps.setString(1, change.status());
        ps.setLong(2, change.orderId());
        ps.addBatch(); // Queues current parameter set.
    }

    int[] counts = ps.executeBatch();
}
~~~

In this example:

1. The SQL has a fixed structure and two `?` placeholders.
2. `setString(1, ...)` and `setLong(2, ...)` bind values for the current parameter set.
3. `addBatch()` adds that parameter set to the batch list.
4. `executeBatch()` asks the driver to execute the queued items.
5. `counts` reports the outcome for each item in insertion order when no batch error occurs.

Argumentless `addBatch()` belongs to `PreparedStatement`. `Statement.addBatch(String sql)` is a separate form for a list of SQL strings; never call `addBatch(String)` on a `PreparedStatement`.

### 3.3. Comparing PreparedStatement and Statement

| API | How to add to batch | When to use |
|---|---|---|
| `Statement` | `statement.addBatch("UPDATE ...")` | Usable for fixed SQL strings containing no untrusted data |
| `PreparedStatement` | `ps.setXxx(...); ps.addBatch();` | Preferred for one repeated SQL template with varying parameter sets |
| `PreparedStatement.executeBatch()` | Executes accumulated list | Returns `int[]` update counts |
| `PreparedStatement.executeLargeBatch()` | Executes batch and returns `long[]` | Useful when counts can exceed `int` range |

`PreparedStatement` separates **SQL structure** from **data values**, protects bind positions against SQL injection, and can allow the DB/driver to reuse prepared resources. How far the driver or server caches execution plans depends on configuration.

### 3.4. Batching is unsuitable for SELECTs returning ResultSet

Per JDBC, batch updates are meant for SQL commands producing update counts or returning no result set. If a command in a batch attempts to return a `ResultSet`, the driver can throw `BatchUpdateException`.

To read many rows, run **one suitable SELECT**, open a `ResultSet`, choose fetch size, and process row by row or paginate. Never queue dozens of `SELECT`s via `Statement.addBatch` expecting multiple `ResultSet`s like an ordinary batch query.

## 4. Chunked batching instead of unbounded accumulation

### 4.1. Why split into chunks?

If you add several million parameter sets to a single `PreparedStatement` before calling `executeBatch`, the driver may hold huge amounts of data on the heap or in native buffers. Oversized batches can also:

- Cause memory pressure or hit driver/DBMS request or packet limits.
- Create transactions holding locks too long if the entire operation waits to commit.
- Make rollbacks expensive if a late item fails.
- Complicate error diagnosis and retries.
- Exceed system limits on bind parameters, SQL size, or transaction logs.

Splitting into `chunk`s—e.g., starting benchmarks around 100–1000 items/batch—is a **benchmarking starting point**, not a universal optimum. Batch size must fit row size, driver, SQL, latency, DBMS, and memory limits.

### 4.2. Chunked batching pattern

~~~java
static int updateInChunks(Connection connection,
                          List<StatusChange> changes,
                          int batchSize) throws SQLException {

    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }

    String sql = "UPDATE orders SET status = ? WHERE order_id = ?";
    int submitted = 0;
    int pending = 0;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        for (StatusChange change : changes) {
            ps.setString(1, change.status());
            ps.setLong(2, change.orderId());
            ps.addBatch();

            submitted++;
            pending++;

            if (pending == batchSize) {
                int[] counts = ps.executeBatch();
                inspectCounts(counts);
                ps.clearBatch();
                pending = 0;
            }
        }

        if (pending > 0) {
            int[] counts = ps.executeBatch();
            inspectCounts(counts);
            ps.clearBatch();
        }
    }
    return submitted;
}
~~~

This snippet is a **logic excerpt**: `StatusChange`, `inspectCounts`, and imports appear in the complete example in Section 13. `clearBatch()` explicitly signals starting a new group; after successful execution, compliant drivers clear the batch list appropriately.

**Important:** completing each chunk does not automatically mean that chunk is committed. Committing depends on the `Connection`'s transaction mode. Never conflate “batch size” with “transaction size.”

### 4.3. Avoid dropping the final partial chunk

Code that calls `executeBatch()` only when `pending == batchSize` forgets trailing items whenever `N` is not divisible by `batchSize`.

~~~text
N = 205 items, batchSize = 100
batch #1: 100
batch #2: 100
batch #3:   5  ← still must call executeBatch
~~~

If the input list is empty, avoid submitting an empty batch.

### 4.4. Batch boundaries do not equal transaction boundaries

One transaction can span multiple batches. For example, 20 chunks × 500 items = 10,000 operations committed together at the end as a single business unit, provided the DBMS/driver supports transactions and all work runs in one transaction.

Conversely, if the application commits every 500 items, each chunk becomes a **separate durability unit**. Previously committed chunks cannot be rolled back by a later `rollback()`.

Choose transaction boundaries for business correctness, not throughput alone.

## 5. Reading update counts properly

### 5.1. Elements of the returned array

When `executeBatch()` completes successfully, the returned `int[]` aligns with the order in which commands were added via `addBatch`.

Each element can be:

| Value | Meaning |
|---|---|
| `0` | Command succeeded, zero rows affected |
| Positive integer | Reported number of affected rows |
| `Statement.SUCCESS_NO_INFO` | Command succeeded, but driver does not know/report row count |
| `Statement.EXECUTE_FAILED` | Item failed; commonly seen in `BatchUpdateException` if driver continues past errors |

Never add `SUCCESS_NO_INFO` as a negative number into a total row count. It is a **status code**, not an affected row count.

### 5.2. Example count validation

~~~java
static void inspectCounts(int[] counts) throws SQLException {
    for (int count : counts) {
        if (count == Statement.SUCCESS_NO_INFO) {
            continue; // Succeeded, row count unknown.
        }
        if (count == Statement.EXECUTE_FAILED) {
            throw new SQLException("A batch command failed");
        }
        if (count < 0) {
            throw new SQLException("Unexpected update count: " + count);
        }

        // count >= 0: row count reported by the driver.
    }
}
~~~

If business logic requires **each UPDATE to modify exactly one row**, `SUCCESS_NO_INFO` does not provide enough proof to confirm that requirement. In that case, use another verification strategy (such as identifier keys, conditional SQL, and appropriate queries/reconciliation), rather than treating `SUCCESS_NO_INFO == 1`.

An `UPDATE` affecting 0 rows is not automatically a JDBC error; `order_id` might not exist or the `WHERE` condition might not match. That interpretation belongs to the business contract.

### 5.3. executeLargeBatch and getLargeUpdateCounts

~~~java
long[] counts = ps.executeLargeBatch();
~~~

`executeLargeBatch()` uses `long[]` to represent potentially large update counts. If a `BatchUpdateException` occurs after `executeLargeBatch`, calling `getLargeUpdateCounts()` avoids 32-bit integer truncation.

Having many **items in a batch** does not make individual update counts exceed `int`; `long[]` is meant for when **a single command can affect a huge number of rows** or a wider count contract is needed.

## 6. BatchUpdateException: one failing item can affect the group

### 6.1. JDBC drivers may stop or continue

When a batch item fails, `executeBatch` throws `BatchUpdateException`. Per the contract:

- A driver may **stop at the first failing command**. `getUpdateCounts()` then contains counts only for commands that succeeded prior to the error.
- A driver may also **continue executing the remaining commands**. The array then contains an entry for every submitted item, with failing items marked `Statement.EXECUTE_FAILED`.

Whichever behavior a driver chooses must be consistent for that DBMS per the JDBC contract, yet applications must never assume “one failing row stops all subsequent rows from running.”

### 6.2. Example error inspection

~~~java
try {
    ps.executeBatch();
} catch (BatchUpdateException e) {
    int[] counts = e.getUpdateCounts();

    System.err.println("Batch failed; reported entries: "
            + counts.length);
    System.err.println("SQLState: " + e.getSQLState());

    for (int i = 0; i < counts.length; i++) {
        if (counts[i] == Statement.EXECUTE_FAILED) {
            System.err.println("Failed batch index: " + i);
        }
    }

    throw e;
}
~~~

This diagnostic snippet belongs where `ps` is in scope. `getUpdateCounts` alone is **not enough** to determine the commit/rollback state of the entire business unit.

With network errors during commit, the client may not even **know for certain** whether the database committed. Never use update count arrays as a substitute for transaction reconciliation, idempotency keys, or uniqueness constraints.

### 6.3. Never blindly retry an entire batch

If a batch fails after some items were already processed by the DB, retrying the whole list without verifying transaction outcome can create duplicate records or repeat side effects.

Retry design should consider:

1. Is the failure transient or permanent (SQLState, vendor code, constraint violation)?
2. Was a wrapping transaction present and verified rolled back?
3. Are the operations **idempotent**?
4. Do unique keys/idempotency keys prevent duplicate writes?
5. Does the database offer an appropriate upsert/merge mechanism whose semantics have been verified?

Never apply a blanket rule like “retry any `SQLException` three times.”

## 7. Transactions, auto-commit, and rollback

### 7.1. Default auto-commit

Per `java.sql.Connection`, a new connection defaults to auto-commit mode: each statement commits upon completion per JDBC semantics.

~~~java
boolean autoCommit = connection.getAutoCommit();
~~~

A program requiring **an entire multi-chunk batch to be atomic** must manage transactions explicitly:

~~~java
connection.setAutoCommit(false);
try {
    updateInChunks(connection, changes, 500);
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
~~~

This snippet assumes `connection` is a connection whose **transaction is owned by this method**, never shared with another request. In real code, wrap it in `try`-with-resources or manage lifecycle via a connection pool/framework per contract.

### 7.2. Define transaction ownership boundaries

Two common designs:

- **Service layer owns the transaction:** acquires the connection, sets `autoCommit=false`, calls DAOs to run multiple chunks, and commits or rolls back once.
- **Framework owns the transaction:** the DAO receives a managed connection/transaction context, executes JDBC only, and **never calls commit/rollback** outside contract.

Never let an internal helper call `commit()` while an outer transaction manager also controls it; that breaks business atomicity.

With pooled connections, ensure `autoCommit`, isolation, read-only, and driver settings are returned in the state expected by the pool. Toggling `autoCommit` during an active transaction can **commit that transaction** per contract; never use `setAutoCommit(true)` as an “easy cleanup” when a prior rollback failed.

### 7.3. Closing a connection does not replace commit/rollback

`Connection.close()` frees resources, yet if a transaction is still open, the outcome can be implementation-dependent. The safe rule is **explicit commit or rollback** before closing.

Buggy example:

~~~java
connection.setAutoCommit(false);
ps.executeBatch();
// Neither committed nor rolled back, assuming close always rolls back.
~~~

Conversely, overly long transactions hold locks, row versions, or logs for too long. Avoid wrapping network waits, user input, or heavy CPU work inside a transaction merely to reduce commit counts when end-to-end atomicity is unnecessary.

### 7.4. When transactions are unsupported

Some data sources or statements have special semantics unlike ordinary DML; DDL can have engine-specific commit rules. If designing atomic multi-batch operations, verify DBMS/driver transaction support via `DatabaseMetaData.supportsTransactions()`, vendor docs, and integration tests.

## 8. What fetch size is and what it is not

### 8.1. A JDBC driver hint

`Statement.setFetchSize(int rows)` hints to the driver how many rows to retrieve from the database when a `ResultSet` needs additional rows.

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT order_id, status FROM orders ORDER BY order_id")) {

    ps.setFetchSize(256);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            String status = rs.getString("status");
            process(orderId, status);
        }
    }
}
~~~

This is a structural pattern: `connection` and `process` are supplied by the application. `setFetchSize(256)` is a **hint for batch fetch chunk size**, not “return only 256 rows.”

### 8.2. Specific API rules

- `rows` must be **non-negative**; negative values may throw `SQLException`.
- `0` means **no hint imposed**, letting the driver decide.
- Default values on an unconfigured `Statement` and how the driver honors the hint are implementation-dependent.
- `ResultSet.setFetchSize(int)` also exists; the `ResultSet` default is inherited from the `Statement` that created it.
- You can adjust fetch size on a `ResultSet` during iteration per contract, though drivers may show no noticeable difference.

Checking `ps.getFetchSize() == 256` does not prove the driver actually created a cursor and loads only 256 rows at a time.

### 8.3. Streaming is not guaranteed on every driver

Some JDBC drivers preload many or all results immediately when executing a query; others use server-side cursors or prefetching. Certain configurations require forward-only result sets, specific transaction modes, or JDBC URL properties to stream effectively.

Therefore:

**`setFetchSize(256)` is not a hard guarantee that the heap holds at most 256 rows.**

For very large result sets, test with your **specific driver, DBMS, version, connection properties, and transaction settings**. Never copy a fetch size configuration from another database engine and claim identical behavior.

### 8.4. Fetch size and data retrieval turns

Suppose there are `R = 10,000` rows and the driver **actually** fetches roughly `F = 250` rows per trip. A rough estimate is about `ceil(R/F) = 40` fetch chunks, excluding metadata, query startup, and protocol overhead.

This model **applies only when the driver truly performs such batched fetching**. If the driver buffers everything upfront, network round trips will differ; if rows are wide, byte transfer and heap become the main bottleneck.

Never treat `ceil(R/F)` as measured JDBC telemetry.

## 9. Fetch size differs from row limits and pagination

### 9.1. Key comparison table

| Tool | Primary effect | What it does not guarantee |
|---|---|---|
| `setFetchSize(256)` | Hints how many rows the driver fetches at a time | Total rows returned by query, hard heap cap |
| `setMaxRows(500)` | Caps maximum rows a JDBC `ResultSet` exposes per contract | That the DBMS scans/reads only 500 rows |
| `SELECT ... FETCH FIRST 500 ROWS ONLY` or `LIMIT` | Limits rows at SQL/DBMS level when syntax supported | Good query plan without suitable indexes/sorting |
| `WHERE order_id > ? ORDER BY order_id` | Key-based window for keyset pagination | Automatic consistency under concurrent modifications |
| `while (rs.next())` processing per row | Reduces objects retained by the application | That the driver is not buffering the entire ResultSet |
| `setQueryTimeout(...)` | Requests execution time limit per driver contract | Absolute end-to-end deadline for the whole business flow |

### 9.2. Example JDBC-level row limit

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT order_id, status FROM orders ORDER BY order_id")) {

    ps.setMaxRows(100);
    ps.setFetchSize(25);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // At most 100 rows appear in the ResultSet.
        }
    }
}
~~~

`setMaxRows(100)` caps the `ResultSet` row count. It does not replace optimizing SQL so the database filters data early. For production queries, limits usually belong in SQL using the DBMS syntax alongside `WHERE` and `ORDER BY`.

### 9.3. Keyset pagination for large datasets

Example using SQL supporting `FETCH FIRST`:

~~~sql
SELECT order_id, status
FROM orders
WHERE order_id > ?
ORDER BY order_id
FETCH FIRST 200 ROWS ONLY
~~~

Bind `?` to the last ID of the previous page. This generally maintains much steadier cost than very large `OFFSET` values when an appropriate index covers `order_id`.

Preconditions:

- `order_id` is a stable ordering key with sufficient uniqueness.
- An index supports the predicate and ordering.
- If rows are inserted/deleted/updated concurrently, define paging semantics and appropriate isolation/snapshots.
- Syntax for `FETCH FIRST`, `LIMIT`, `OFFSET`, and limit parameter binding depends on the DBMS.

**Fetch size and pagination can work together**: pagination bounds total rows per request; fetch size hints how the driver streams that request's rows.

## 10. Reading ResultSet properly without heap pressure

### 10.1. Processing row by row

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT order_id, status FROM orders")) {

    ps.setFetchSize(200);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong(1);
            String status = rs.getString(2);
            handleRow(id, status);
        }
    }
}
~~~

If `handleRow` finishes processing each row and releases references, the application avoids holding a huge `List` of all results. Drivers may still buffer internally, so this is **application-layer memory reduction**, not guaranteed end-to-end streaming.

### 10.2. Do not collect everything into memory just to export or aggregate

~~~java
List<Order> all = new ArrayList<>();

while (rs.next()) {
    all.add(new Order(rs.getLong(1), rs.getString(2)));
}
~~~

If the query returns millions of rows, the list grows with dataset size. When exporting files, computing aggregates, or forwarding messages downstream, process row by row or in chunks instead of retaining everything.

If the goal is merely counting rows, usually let the database compute it:

~~~sql
SELECT COUNT(*) FROM orders WHERE status = ?
~~~

instead of transferring every row to Java just to increment a counter. If per-row application transformations are necessary, weigh the cost and safety of each option.

### 10.3. Closing ResultSet, PreparedStatement, and Connection

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {

    while (rs.next()) {
        // Process each row.
    }
}
~~~

`Connection`, `PreparedStatement`, and `ResultSet` all implement `AutoCloseable`. `try`-with-resources closes them in reverse order of acquisition.

In this example `dataSource` and `sql` are pre-declared, and `sql` has no unbound placeholders. In methods receiving a framework-managed connection, **never close the connection** if the caller owns its lifecycle.

Holding `ResultSet` and connections open too long while calling external services or doing heavy computation can exhaust pools, hold transactions/locks, and spike tail latency.

## 11. N+1 queries: a bigger culprit than fetch size

### 11.1. One query for the list, N queries for details

~~~java
List<Order> orders = loadOrders();

for (Order order : orders) {
    List<OrderItem> items = loadItems(order.id());
    // ...
}
~~~

This example is structural. If `loadOrders` runs one SQL query and `loadItems` runs one SQL query per order, the program executes **1 + N queries**, even if each individual query is fast.

With N = 500, the application can send 501 query executions. Raising fetch size on the first query **does not** eliminate those 500 detail queries.

### 11.2. Set-based solution: JOIN

~~~sql
SELECT o.order_id, o.status,
       i.item_id, i.product_code
FROM orders o
LEFT JOIN order_items i ON i.order_id = o.order_id
WHERE o.order_id BETWEEN ? AND ?
ORDER BY o.order_id, i.item_id
~~~

One combined query can replace hundreds of individual calls. However, `JOIN` has trade-offs:

- One-to-many relationships repeat parent `orders` columns across multiple result rows.
- Multiple one-to-many joins in one query can create large Cartesian row multiplication.
- Appropriate indexes, predicates, and query plans are still required.
- Orders with zero items must be handled properly.

There is no rule that “joining every table in one SELECT is always best.”

### 11.3. Two-phase solution: list query followed by IN detail query

~~~sql
-- Query 1: retrieve filtered/paginated order list.
SELECT order_id, status
FROM orders
WHERE status = ?
ORDER BY order_id

-- Query 2: retrieve items for the current page's order IDs.
SELECT order_id, item_id, product_code
FROM order_items
WHERE order_id IN (?, ?, ?, ?)
~~~

This keeps query count bounded by chunk count rather than one query per order. If the `IN` list gets too long, chunk according to driver/DB limits or use DBMS-appropriate temp tables/array parameters/TVPs.

Never concatenate user IDs into SQL strings; generate a **controlled number of placeholders** and bind each value.

### 11.4. Example parameterized IN-clause builder

~~~java
static Map<Long, String> loadStatuses(Connection connection,
                                     List<Long> ids)
        throws SQLException {

    if (ids.isEmpty()) {
        return Map.of();
    }

    String placeholders =
            String.join(", ", Collections.nCopies(ids.size(), "?"));

    String sql = "SELECT order_id, status FROM orders "
            + "WHERE order_id IN (" + placeholders + ")";

    Map<Long, String> result = new HashMap<>();

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        for (int i = 0; i < ids.size(); i++) {
            ps.setLong(i + 1, ids.get(i));
        }

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                result.put(rs.getLong(1), rs.getString(2));
            }
        }
    }
    return result;
}
~~~

This is an illustrative method assuming appropriate `java.sql.*` and `java.util.*` imports. For huge lists, wrap this in a chunking policy; never generate tens of thousands of `?` markers without checking database limits.

An empty `ids` list is handled upfront to avoid invalid `IN ()` syntax on many DBMSs. `Map` order is not guaranteed to match input order; if deterministic ordering is needed, re-sort at the application layer.

### 11.5. Batch selecting and batch updating are different

Some ORMs use the term “batch fetching” to describe loading associations for multiple entities via an `IN` query or similar strategy. That is **not equivalent to** `PreparedStatement.addBatch()` for DML.

| Problem | Technique |
|---|---|
| Updating 500 records | PreparedStatement batching |
| Reading 500 records over one cursor | Fetch size / ResultSet |
| Reading 500 detail sets for 500 IDs | Set-based JOIN / IN, avoiding N+1 |
| Needing only 20 records per page | SQL pagination / limit |
| Counting matching records | SQL aggregate such as `COUNT(*)` |
| Needing only a few columns | Explicit projection, avoiding unnecessary `SELECT *` |

## 12. Priority order when optimizing round trips

### 12.1. First eliminate unnecessary work

Optimization usually works best top-down:

1. **Select only needed data:** project only required columns, filter early with predicates, avoid loading unused BLOB/CLOBs.
2. **Eliminate N+1:** query by sets and remove repeated round trips.
3. **Tune queries/plans:** indexes, execution plans, DB statistics, and join orders.
4. **Batch writes:** reuse SQL templates and tune batch size.
5. **Tune fetch size:** measure latency, memory, and driver behavior on large row sets.
6. **Tune transactions and pools:** avoid long transactions and idle-held connections.
7. **Re-measure under realistic conditions:** never pick parameters from synthetic benchmarks mismatched to actual workloads.

Increasing fetch size from 100 to 1000 will not fix an unwanted full-table scan or an N+1 loop.

### 12.2. Query plans and indexes

If `WHERE status = ? ORDER BY order_id` matches millions of rows, index effectiveness depends on selectivity, data distribution, database engine, and update workload. Inspect `EXPLAIN`/query plans on the DBMS rather than blindly adding indexes.

Reading query plans also reveals whether the DB is sorting huge row sets, scanning whole tables, or joining inefficiently. Fewer JDBC round trips do not guarantee lower DB CPU and I/O.

### 12.3. Avoid SELECT *

~~~sql
SELECT order_id, status, amount
FROM orders
WHERE status = ?
~~~

When only three fields are needed, avoid reading large text/blob or JSON payloads unnecessarily. Row width impacts network transfer and buffering; the same fetch size of 1000 can be tiny for a few integers yet massive for wide text columns.

## 13. Complete Java example: batch UPDATE + ResultSet reading

`JdbcBatchFetchDemo.java` is designed to **compile using only the Java SE API**, while **running** requires a JDBC driver and a real database. It has no framework dependencies or Java preview features.

Assume the database has this table:

~~~sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
~~~

This DDL is illustrative and should be adjusted if your DBMS uses different syntax or data types. For illustration, `order_id` 101 and 102 may already exist; if absent, `UPDATE` affects 0 rows while the SQL itself still executes cleanly.

### 13.1. Source code

~~~java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;

public final class JdbcBatchFetchDemo {

    record StatusChange(long orderId, String status) {
        StatusChange {
            Objects.requireNonNull(status, "status");
        }
    }

    record OrderView(long orderId, String status) {}

    static int updateInChunks(Connection connection,
                              List<StatusChange> changes,
                              int batchSize) throws SQLException {

        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be > 0");
        }
        Objects.requireNonNull(changes, "changes");

        if (connection.getAutoCommit()) {
            throw new IllegalStateException(
                    "Caller must own a manual transaction");
        }
        if (!connection.getMetaData().supportsBatchUpdates()) {
            throw new SQLException("JDBC driver does not support batches");
        }

        String sql = "UPDATE orders SET status = ? WHERE order_id = ?";
        int pending = 0;
        int submitted = 0;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setQueryTimeout(30); // Hint/semantics depend on driver.

            for (StatusChange change : changes) {
                ps.setString(1, change.status());
                ps.setLong(2, change.orderId());
                ps.addBatch();

                submitted++;
                pending++;

                if (pending == batchSize) {
                    inspectCounts(ps.executeBatch(), pending);
                    ps.clearBatch();
                    pending = 0;
                }
            }

            if (pending > 0) {
                inspectCounts(ps.executeBatch(), pending);
                ps.clearBatch();
            }
        }

        // Number of submitted parameter sets, not total affected rows.
        return submitted;
    }

    private static void inspectCounts(int[] counts, int expected)
            throws SQLException {

        if (counts.length != expected) {
            throw new SQLException(
                    "Unexpected batch update count length: "
                            + counts.length);
        }

        for (int count : counts) {
            if (count == Statement.SUCCESS_NO_INFO) {
                continue;
            }
            if (count == Statement.EXECUTE_FAILED) {
                throw new SQLException("A batch command failed");
            }
            if (count < 0) {
                throw new SQLException("Unexpected count: " + count);
            }
        }
    }

    static int readOrders(Connection connection,
                          int fetchSize,
                          int maxRows,
                          Consumer<OrderView> visitor)
            throws SQLException {

        if (fetchSize <= 0 || maxRows <= 0) {
            throw new IllegalArgumentException(
                    "fetchSize and maxRows must be > 0");
        }
        Objects.requireNonNull(visitor, "visitor");

        String sql = "SELECT order_id, status "
                + "FROM orders ORDER BY order_id";

        try (PreparedStatement ps = connection.prepareStatement(
                sql,
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.CONCUR_READ_ONLY)) {

            ps.setFetchSize(fetchSize); // Driver hint.
            ps.setMaxRows(maxRows);     // JDBC ResultSet row limit.

            try (ResultSet rs = ps.executeQuery()) {
                int seen = 0;

                while (rs.next()) {
                    OrderView row = new OrderView(
                            rs.getLong(1),
                            rs.getString(2));
                    visitor.accept(row);
                    seen++;
                }

                return seen;
            }
        }
    }

    public static void main(String[] args) throws SQLException {
        if (args.length != 1) {
            System.err.println(
                    "Usage: java JdbcBatchFetchDemo <jdbc-url>");
            return;
        }

        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (user == null || password == null) {
            System.err.println(
                    "Set JDBC_USER and JDBC_PASSWORD environment variables");
            return;
        }

        String url = args[0];

        // WRITE: standalone transaction, explicit commit/rollback.
        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {

            connection.setAutoCommit(false);
            try {
                int submitted = updateInChunks(
                        connection,
                        List.of(
                                new StatusChange(101, "READY"),
                                new StatusChange(102, "READY")),
                        100);

                connection.commit();
                System.out.println("Submitted updates: " + submitted);
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }

        // READ: separate connection, resources auto-closed.
        try (Connection connection =
                     DriverManager.getConnection(url, user, password)) {

            int seen = readOrders(
                    connection,
                    5, 10,
                    row -> System.out.println(
                            row.orderId() + " -> " + row.status()));

            System.out.println("Rows returned: " + seen);
        }
    }
}
~~~

### 13.2. Compiling and running

~~~bash
javac JdbcBatchFetchDemo.java
~~~

To run, supply the matching DBMS JDBC driver on the runtime classpath/module path, create the `orders` table, and set environment variables:

~~~text
JDBC_USER=<database-user>
JDBC_PASSWORD=<database-password>
~~~

Then run (replacing the JDBC URL with your DBMS's URL):

~~~bash
java -cp "<driver-jar>:." JdbcBatchFetchDemo "<jdbc-url>"
~~~

The classpath flag above uses `:` per Unix conventions; on Windows use `;`, or configure the run classpath via your IDE or build tool. The example omits a concrete URL, user, or password because connection environments vary. **Never store real passwords in documentation, source code, or shell history.** Environment variables work for demos, whereas production systems should integrate an appropriate secret manager.

### 13.3. What is guaranteed and what is not?

- `PreparedStatement` keeps the SQL template fixed with bound values, never concatenating data into SQL text.
- Write operations share **one transaction** via `setAutoCommit(false)` and commit only after all write logic succeeds.
- On JDBC/runtime error in the write block, the code attempts `rollback` and preserves any rollback failure as a suppressed exception.
- `readOrders` processes row by row without allocating a large list in Java.
- `setFetchSize(5)` is a hint; `setMaxRows(10)` sets a `ResultSet` row limit.
- The code **does not guarantee** network round-trip counts, driver heap usage, cross-DBMS performance, or server prefetch behavior.
- `submitted` is the number of parameter sets added to the batch, **not the number of rows actually modified**.
- If the connection drops right during commit, verify transaction status via application policy; a rollback attempt does not always prove the final outcome.
- Whether `setQueryTimeout(30)` applies to the whole batch or per command can depend on the JDBC driver; never treat it as an end-to-end deadline.

### 13.4. Transaction design with a connection pool

In production systems, replace basic `DriverManager` with a properly configured `DataSource`/connection pool. Let the service or transaction manager own `commit`/`rollback`, while the DAO only executes `PreparedStatement`s.

Example method receiving a connection:

~~~java
static void saveWithExistingTransaction(Connection connection,
                                        List<StatusChange> changes)
        throws SQLException {

    // Caller owns the connection and transaction.
    updateInChunks(connection, changes, 500);

    // DO NOT commit here; the caller decides.
}
~~~

Do not mix a “method receiving a connection” pattern with closing or committing a connection that the caller is using across multiple business steps.

## 14. Optimizing batch size and fetch size through measurement

### 14.1. Experiment strategy

A meaningful benchmark keeps constant:

- JDK version, JDBC driver, DBMS, schema, and indexes.
- Row payload size, insert/update ratio, and transaction isolation.
- Connection count, concurrency, hardware, and network conditions.
- Adequate warm-up for both application and database, avoiding measuring initial connection creation as steady-state latency.
- Commit/rollback policy and dataset size large enough to reflect the workload.
- Tracking throughput, p50/p95/p99 latency, DB CPU/I/O, Java heap/GC, lock waits, and pool waits.

Example batch sizes **for experimentation only**, not fixed recommendations:

~~~text
Batch size: 1, 32, 128, 512, 1000
Fetch size: driver default (0), 32, 128, 512
~~~

A driver may speed up from batch size 1 to 128, yet degrade at 1000 due to packet limits, lock contention, or memory pressure. Decide from measurements on your actual workload.

### 14.2. KPIs to observe

| Metric | What it reveals |
|---|---|
| JDBC executions / request | How many commands a single business operation sends |
| DB round trips / request | Number of network exchanges, if driver/DB exposes it |
| Rows read / rows returned | Whether SQL scans unnecessary rows |
| Rows affected / batch | Efficiency and outcome of updates |
| Batch throughput (rows/s) | Overall write throughput |
| p95/p99 latency | Tail experience on slower requests |
| Heap/GC | Whether driver or application retains excessive data |
| Connection-pool wait | Whether connections are held too long |
| Transaction duration / lock wait | Whether batching/reading increases contention |
| DB CPU, disk IO, network bytes | Whether the real bottleneck sits in the DB or application |

Optimizing only one metric risks unwanted trade-offs. High batch throughput with heavy lock waits can slow down concurrent online requests.

### 14.3. Driver configuration is part of the experiment

Some drivers support rewriting batches into multi-row inserts, server-side prepared statements, or server-side cursors through vendor options. These options are **not universal `java.sql` standards** and can affect generated keys, reported update counts, or transactions.

Read the documentation for the **exact driver version** before enabling vendor options; never assume one driver's properties apply to another.

## 15. Common mistakes

| Mistake | Risk | Improvement |
|---|---|---|
| Looping `executeUpdate()` for thousands of records | High DB call overhead | Consider `PreparedStatement.addBatch()` and `executeBatch()` |
| Buffering millions of parameter sets before execute | Memory pressure, huge batches/transactions | Split into chunks and measure limits |
| Executing batch only when reaching exact size `B` | Drops the final partial chunk | Flush remaining items after the loop |
| Confusing batch size with transaction size | Commits misaligned with business boundaries | Separate batch chunks from commit scope |
| Assuming batch = one network round trip | Misjudged performance | Check driver behavior and measure round trips |
| Adding `SUCCESS_NO_INFO` into total row count | Corrupts total row count | Treat as a success status code |
| Treating update count 0 as always a failure | Not true for all business rules | Define contract for 0-row UPDATEs |
| Retrying whole batch after `BatchUpdateException` | Duplicate data/side effects | Idempotency, rollback, outcome verification |
| Calling close without commit/rollback | Transaction outcome implementation-dependent | Explicitly commit or roll back |
| Toggling `setAutoCommit(true)` after failure to “clean up” | Can commit an unhandled transaction | Handle transaction state properly |
| Thinking `setFetchSize(100)` returns 100 rows | Wrong semantics | Use SQL pagination or `setMaxRows` for row limits |
| Thinking fetch size guarantees driver streaming | Driver may preload all rows | Check driver settings and measure heap |
| Raising fetch size to fix N+1 queries | N+1 remains unfixed | Use JOINs / batch fetching / set queries |
| Concatenating user IDs into `IN (...)` strings | SQL injection, poor SQL plan caching | Generate placeholders and bind |
| `SELECT *` on wide rows | Excess network, buffers, and GC | Project only required columns |
| Counting rows by fetching all into Java | Needless network traffic and heap use | Use `COUNT(*)` or SQL aggregates |
| Holding transactions open during external service calls | Long locks and pool exhaustion | Minimize transaction scope |
| Assuming bigger batch size is always better | Bottleneck shifts to DB locks/heap | Benchmark reasonable sizes |
| Ignoring `supportsBatchUpdates()` | Varying failures across drivers | Inspect `DatabaseMetaData` and integration-test |
| Treating `setQueryTimeout` as an absolute deadline | Enforcement varies by driver | Bound across app, driver, and DB layers appropriately |

## 16. Checklist for designing efficient database access

Before deploying a feature to production:

1. **Count SQL executions** per request, spotting N+1 loops and repeated work that can be consolidated.
2. **Choose the right data scope:** fetch only needed rows/columns with appropriate predicates and indexes.
3. **Separate READs and WRITEs:** `SELECT`s need fetch size/pagination; repeated DML may need batching.
4. **Reuse `PreparedStatement`** within an appropriate scope and bind values via `?`.
5. **Chunk batches** to a measured size and flush the trailing chunk.
6. **Inspect update counts** properly, including `SUCCESS_NO_INFO` and `BatchUpdateException` paths.
7. **Set transaction boundaries** around business atomicity; commit/roll back explicitly.
8. **Avoid uncontrolled retries:** define idempotency and state checks after network failures.
9. **Choose fetch size** by benchmarking on the target driver/DBMS; never use it as a result-count limit.
10. **True streaming?** Verify driver behavior, connection options, `ResultSet` type, and heap.
11. **Eliminate N+1** via JOINs, set queries, or equivalent ORM mechanisms.
12. **Bound result rows** via SQL pagination/keyset ranges instead of holding full lists.
13. **Close JDBC resources** properly with `try`-with-resources and clear ownership.
14. **Control time and volume:** query timeouts, pool waits, transaction length, network failures.
15. **Measure both DB and Java:** plans, round trips, p95 latency, memory, and lock contention.
16. **Test failures:** duplicate keys, mid-batch errors, rollback errors, timeouts, and driver-specific generated keys.

## 17. Self-check questions

1. What distinguishes a logical SQL statement, a JDBC execution, and a network round trip?
2. How does `PreparedStatement.addBatch()` differ from `Statement.addBatch(String)`?
3. Why is batching unsuitable for sending a list of `SELECT` queries returning `ResultSet`s?
4. With 205 items and batch size 100, how many `executeBatch()` calls are needed to submit all items?
5. In what order do elements of the `executeBatch()` array correspond to submitted commands?
6. How many rows does `Statement.SUCCESS_NO_INFO` indicate a command modified?
7. If one item in a batch fails, is the driver required to stop all remaining items?
8. Why are rolling back a transaction and retrying a batch two separate decisions?
9. What property does `setAutoCommit(false)` help achieve when multiple chunks belong to one business unit?
10. Why should you not simply call `Connection.close()` and assume the transaction rolls back?
11. Does `setFetchSize(256)` cap the query to return at most 256 rows?
12. How does `setMaxRows(100)` differ from SQL-level pagination?
13. Can a driver ignore or interpret fetch size differently from what configuration expects?
14. Does `fetchSize=250` over 10,000 rows guarantee exactly 40 network round trips?
15. Why does raising fetch size fail to fix N+1 queries?
16. When can a `JOIN` cause row multiplication, and why is a two-phase query sometimes better?
17. Why is `IN (?, ?, ...)` safer than concatenating IDs directly into SQL?
18. Why should you not read all rows into an `ArrayList` just to compute `COUNT`?
19. In `JdbcBatchFetchDemo`, is `submitted` the number of rows actually updated?
20. Which metrics would you inspect before concluding batch size 1000 is better than 100?
21. If connection drops during commit, why may the final transaction outcome be ambiguous?
22. What should you keep in mind when using a transaction manager or pooled connection instead of `DriverManager`?

## 18. Official Java SE 27 documentation

- [Java SE 27 API — PreparedStatement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html): `addBatch()`, parameter binding, statement reuse, and execution methods.
- [Java SE 27 API — Statement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Statement.html): `executeBatch`, `executeLargeBatch`, `setFetchSize`, `setMaxRows`, `setQueryTimeout`, and update count constants.
- [Java SE 27 API — BatchUpdateException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/BatchUpdateException.html): update counts on batch failure, driver stop/continue behavior, `getLargeUpdateCounts`.
- [Java SE 27 API — ResultSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/ResultSet.html): cursor, `next()`, `setFetchSize`, and result lifecycles.
- [Java SE 27 API — Connection](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html): auto-commit, transactions, `commit`, `rollback`, and resources.
- [Java SE 27 API — DatabaseMetaData](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/DatabaseMetaData.html): `supportsBatchUpdates` and DBMS/driver capabilities.
- [Java SE 27 API — DriverManager](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/DriverManager.html): basic JDBC connections.
- [Java SE 27 API — DataSource](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html): connection source management abstraction.
- [Java SE 27 API — SQLException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html): `SQLState`, vendor error codes, cause, and exception chains.
- [Java SE 27 API — SQLTimeoutException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLTimeoutException.html): timeout errors reported by the driver.
