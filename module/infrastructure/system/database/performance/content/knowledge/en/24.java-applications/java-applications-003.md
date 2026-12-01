# PreparedStatement, Bind Parameters, and Statement Reuse

Java applications frequently send the same SQL statement repeatedly with different values: looking up an order by ID, updating inventory, recording individual events, or listing records by tenant. If an application concatenates values into a SQL string and resends it every time, it creates SQL injection risks while causing the statement text to change constantly. JDBC provides PreparedStatement to keep SQL structure stable and pass values via bind parameters.

Within **DATABASE_PERFORMANCE**, database performance optimization must rely on workload measurement, execution plans, statistics, and data access mechanisms. PreparedStatement standardizes how statements and data types are sent, which can reduce parsing overhead or enable plan reuse depending on the driver and DBMS. Actual effectiveness also depends on Connection lifecycle, the connection pool, parameter types, data skew, and how the database plans queries.

This lesson covers using PreparedStatement properly, binding values safely, reusing statements within a connection, understanding statement caches and server-side preparation, handling typed parameters, batching, and verifying results with metrics.

## 1. Statement and PreparedStatement in JDBC

JDBC offers several types of SQL execution objects:

- **Statement:** sends a complete SQL string, typically created for statements without bind parameters.
- **PreparedStatement:** represents a SQL statement with positional placeholders, using setXxx methods to assign values before execution.
- **CallableStatement:** invokes stored procedures or functions via the JDBC mechanism.

Example with Statement:

~~~java
String sql = "SELECT order_id FROM orders WHERE customer_id = " + customerId;
try (Statement st = connection.createStatement();
     ResultSet rs = st.executeQuery(sql)) {
    // Read results
}
~~~

String concatenation produces a different SQL string per customerId. If the value comes from a request, a user could inject unexpected SQL syntax. Even when the value is validated, generating many distinct SQL strings can reduce statement or plan reuse in some systems.

Using PreparedStatement:

~~~java
String sql = "SELECT order_id FROM orders WHERE customer_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            // Process orderId
        }
    }
}
~~~

The question mark is a placeholder for a value. Parameter indices in JDBC are 1-based. The application assigns values with setLong, setString, or the corresponding method, then calls executeQuery, executeUpdate, or execute.

### Stable SQL Structure

The SQL statement has a fixed structure:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id = ?
~~~

The customer_id value is transmitted separately. This helps the database and driver distinguish SQL syntax from data. It also enables the driver or database to prepare, cache, or reuse a single statement form, though JDBC does not guarantee that every driver performs server-side preparation or reuses execution plans.

## 2. Bind Parameters Protect Data and Statements

Bind parameters pass values as typed data. Values containing quotes, semicolons, or SQL-like strings are still treated as parameter values rather than concatenated into syntax.

Example looking up a user by email:

~~~java
String sql = "SELECT user_id FROM users WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);

    try (ResultSet rs = ps.executeQuery()) {
        // Process results
    }
}
~~~

If email contains quotes and SQL expressions, the database still compares that entire string against the email column. It does not execute the string content as part of the statement.

### Do Not Concatenate Values into SQL

Do not write:

~~~java
String sql = "SELECT * FROM users WHERE email = '" + email + "'";
~~~

Nor should you manually escape quotes as a substitute for bind parameters. Manual escaping is error-prone across encodings, data types, special characters, and engine-specific rules.

### Placeholders Only Substitute Values

Placeholders cannot replace table names, column names, keywords, or sort directions:

~~~sql
SELECT * FROM ? ORDER BY ? ?
~~~

The question marks in this example do not cause the database to substitute a table name, column name, and DESC. Bind parameters are for value expressions, not SQL structure.

If you need dynamic sort columns, map the user's choice against an allowlist of permitted identifiers:

~~~java
Map<String, String> sortColumns = Map.of(
    "created", "created_at",
    "amount", "total_amount"
);

String sortColumn = sortColumns.get(requestedSort);
if (sortColumn == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT order_id, created_at, total_amount " +
             "FROM orders ORDER BY " + sortColumn + " " + direction;
~~~

In this example, sortColumn can only take values from an application-defined allowlist; direction is derived from a boolean rather than taking arbitrary SQL fragments directly from the request. All other data values must still be bound with PreparedStatement.

## 3. Binding Parameters with the Correct Data Type

JDBC provides multiple methods for setting parameters. Choose a type matching the column type to avoid implicit conversions and preserve exact semantics.

| Common SQL Data Type | Suggested JDBC Method |
|---|---|
| SMALLINT / INTEGER | setShort / setInt |
| BIGINT | setLong |
| DECIMAL / NUMERIC | setBigDecimal |
| REAL / FLOAT / DOUBLE | setFloat / setDouble |
| VARCHAR / TEXT | setString |
| BOOLEAN | setBoolean |
| DATE | setDate or setObject(LocalDate) |
| TIMESTAMP | setTimestamp or setObject(LocalDateTime) |
| TIMESTAMP WITH TIME ZONE | setObject with driver-appropriate temporal type |
| BINARY / VARBINARY | setBytes |
| SQL NULL | setNull or setObject with explicit SQL type |

Exact mappings depend on the JDBC driver and DBMS. With JDBC 4.2 and above, many drivers support java.time via setObject/getObject, though you should still verify your driver version.

Example binding a monetary amount:

~~~java
String sql = "INSERT INTO payments (payment_id, amount) VALUES (?, ?)";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, paymentId);
    ps.setBigDecimal(2, amount);
    ps.executeUpdate();
}
~~~

Use BigDecimal for currency and decimals requiring exact precision. Do not convert through double when business logic requires exact decimal arithmetic.

### Parameter Types Must Match Columns

Suppose customer_id is BIGINT, yet the application binds it as a VARCHAR string. Some engines may perform implicit conversion. If the conversion is applied to the column or alters comparison semantics, an index may not be used as expected.

Bind the correct type, check the execution plan, and watch for implicit conversion warnings if the engine provides them. Never rely on automatic database type coercion to skip proper data typing.

### Binding SQL NULL

Not every Java null is inferred with the right SQL type by the driver. When needed, use setNull with JDBC Types:

~~~java
ps.setNull(1, Types.BIGINT);
~~~

Or use setObject with an explicit SQL type if supported by the driver:

~~~java
ps.setObject(1, null, Types.VARCHAR);
~~~

SQL NULL differs from an empty string and zero. Comparisons against NULL normally require IS NULL or IS NOT NULL; do not write column = NULL to match null values.

### Dates, Times, and Time Zones

For temporal data, align semantics across Java, the JDBC driver, and the column type. LocalDate represents a calendar date without a time zone; Instant represents a point on the timeline; LocalDateTime carries no time zone information. Do not pick a type merely for conversion convenience.

If the database stores UTC timestamps, clearly define conversion conventions and check driver/session time zone settings. For time-zone-aware timestamps, verify DBMS behavior because storage and display rules differ across engines.

## 4. Bind All Parameters on Every Execution

A PreparedStatement can be executed multiple times. Parameter values from a previous execution may persist on the object if the application does not reassign them. Therefore, set every required placeholder before each execute.

Example:

~~~java
String sql = "UPDATE inventory SET quantity = ? WHERE sku = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, 20);
    ps.setString(2, "SKU-100");
    ps.executeUpdate();

    ps.setInt(1, 35);
    ps.setString(2, "SKU-200");
    ps.executeUpdate();
}
~~~

Each call sets both parameters. Do not rely on leftover statement state to skip a setXxx call.

### clearParameters

JDBC provides clearParameters to clear previously assigned parameter values. This is useful in certain complex reuse flows, but it does not replace the requirement to bind all parameters. If every placeholder is bound before execute, calling clearParameters between runs is usually unnecessary.

### Do Not Share a Statement Concurrently

A PreparedStatement is tied to a Connection and holds parameter state, ResultSet references, and execution state. Do not share the same PreparedStatement instance across multiple threads executing concurrently. Create statements within the scope of work using a connection and close resources when finished.

## 5. Reusing PreparedStatement Within a Connection

When running the same SQL for multiple records, create the PreparedStatement once, then bind parameters and execute repeatedly on the same connection.

~~~java
String sql = "UPDATE inventory SET quantity = ? WHERE sku = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    for (InventoryChange change : changes) {
        ps.setInt(1, change.quantity());
        ps.setString(2, change.sku());
        ps.executeUpdate();
    }
}
~~~

This avoids calling prepareStatement on every loop iteration and keeps the SQL structure stable. However, each executeUpdate may still be a separate round trip to the database. For large row counts, batching can reduce round trips.

### Statement Lifetime

A PreparedStatement belongs to the Connection that created it. Once the connection closes, associated statements can no longer be used. With a connection pool, close normally returns the connection to the pool; the pool manages state resets and may integrate statement caching depending on configuration.

Never store a PreparedStatement globally in a singleton or static field if it is bound to a shared connection. Doing so can exhaust the pool, introduce concurrency bugs, and hold resources open too long.

### Closing ResultSet and PreparedStatement

Use try-with-resources to close ResultSet, PreparedStatement, and Connection:

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read row
        }
    }
}
~~~

ResultSet is normally tied to its statement. Closing in proper order releases cursors, buffers, and driver/database resources. Do not hold a ResultSet open while the application waits on users or calls external services.

## 6. PreparedStatement, Driver Cache, and Server-Side Prepare

The name PreparedStatement in JDBC does not guarantee a compiled execution plan permanently stored on the server.

We can distinguish several layers:

1. **JDBC object:** the PreparedStatement instance in the application.
2. **Driver-side handling:** the driver may cache metadata, reuse protocol packets, or cache statements.
3. **Server-side prepared statement:** the database may create a prepared statement within the session.
4. **Execution plan cache:** the database may store or reuse plans, depending on the engine and optimizer policy.

A driver may emulate prepared statements by sending bound SQL via its wire protocol, or switch to server-side preparation after a threshold number of executions. Configuration, thresholds, and behavior depend on driver and version.

### PreparedStatement Does Not Guarantee Plan Caching

Using PreparedStatement keeps SQL stable and binds values safely. It does not guarantee:

- That the database parses only once over the entire application lifetime.
- That plans are always reused.
- That every parameter value shares the same optimal plan.
- That a statement object survives after the connection closes.
- That every driver uses server-side prepare by default.

Check driver documentation, connection string settings, and server metrics to observe actual behavior.

### Connection Pools and Statement Caches

Connection pools normally reuse physical connections. Some pools or JDBC drivers support caching PreparedStatements per connection. When the application closes a statement, the driver may retain it internally for reuse instead of freeing it immediately.

Statement caches have size limits and memory overhead. If an application generates countless distinct SQL strings by concatenating literals or spawning many variants, the cache easily thrashes. Stable SQL text improves cache hit rates.

Do not expand caches unboundedly. Monitor statement counts, cache hits/misses if exposed by the driver, connection counts, memory, and active server-side prepared statements.

## 7. Plan Reuse and Skewed Parameter Distributions

A single SQL statement may be invoked with parameter values of vastly different selectivity. For example:

- Tenant A has only 100 orders.
- Tenant B has 20 million orders.
- Status CANCELLED is rare.
- Status PAID covers most of the table.

An index seek plan may fit the small tenant well but perform poorly for the large tenant. A scan plan may make sense for the large tenant but waste work for the small tenant.

### Parameter Sniffing and Parameter-Sensitive Plans

Some DBMSs inspect parameter values during compilation or optimization to estimate cardinality. A plan built for one parameter group may be reused for another group with a very different distribution.

SQL Server is commonly known for parameter sniffing and offers mechanisms for parameter-sensitive plans depending on version. PostgreSQL can choose custom or generic plans for prepared statements according to its version's rules. MySQL also has its own statement preparation and optimizer mechanics; do not carry over terminology or assumptions from other engines to MySQL.

### How to Investigate

1. Capture representative parameter groups, not just a single value.
2. Compare estimated rows against actual rows.
3. Collect execution plans for small/large tenants, rare/common statuses, and short/long date ranges.
4. Inspect the engine's plan cache or prepared statement behavior.
5. Measure p50/p95/p99 per parameter group.
6. Check indexes, statistics, and filter predicates before resorting to hints or forced recompiles.

### Do Not Break SQL Stability with Arbitrary Literals

Concatenating values into SQL strings to force separate plans can fragment the plan cache and spike parse/compile CPU. If different parameter groups genuinely need different plans, use parameter-sensitive plan features, query variants, recompiles, or engine-supported hints only after measuring and understanding trade-offs.

## 8. IN Clauses and Dynamic Parameter Lists

One placeholder represents a single value, not an entire list. The statement:

~~~sql
SELECT order_id
FROM orders
WHERE order_id IN (?)
~~~

does not automatically turn a string parameter like "10,20,30" into three numeric values. The database may treat it as a single value or coerce types according to engine rules.

### Generating Placeholders Based on List Size

You can generate the number of question marks based on element count, then bind each value:

~~~java
List<Long> ids = List.of(10L, 20L, 30L);

String placeholders = String.join(
    ",",
    Collections.nCopies(ids.size(), "?")
);

String sql = "SELECT order_id FROM orders WHERE order_id IN (" +
             placeholders + ")";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (int i = 0; i < ids.size(); i++) {
        ps.setLong(i + 1, ids.get(i));
    }

    try (ResultSet rs = ps.executeQuery()) {
        // Read results
    }
}
~~~

Here only the placeholder count is generated dynamically; each element's value is still bound. Cap the list size to avoid overly long SQL strings, exceeding bind parameter limits, or generating excessive statement variants.

### Empty Lists

If the list is empty, do not generate IN () because that syntax is invalid on many DBMSs. Decide the business behavior: return an empty result immediately in the application, or emit an always-false predicate such as 1 = 0.

### Array Parameters and Table-Valued Parameters

Some engines support passing arrays, table-valued parameters, or similar constructs. These can be better options for large lists, though the APIs and syntax are not portable. Consult driver/database documentation and benchmark against multiple placeholders.

## 9. LIKE, Wildcards, and Bind Parameters

PreparedStatement protects values from becoming SQL syntax, but it does not alter LIKE wildcard semantics.

Example:

~~~java
String sql = "SELECT customer_id FROM customers WHERE name LIKE ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, prefix + "%");
    // execute
}
~~~

If prefix is "An", the predicate matches names starting with An. If a user enters percent or underscore characters, those characters still act as LIKE wildcards.

If business logic requires literal substring matching, escape wildcard characters using engine syntax and declare an appropriate ESCAPE clause. Bind parameters must still be used; wildcard escaping only handles search semantics and does not replace SQL injection protection.

A B-tree index can support prefix LIKE in certain collations/engines, whereas LIKE '%text%' generally cannot use a standard B-tree for prefix seeks. Choose full-text, trigram, or search indexes suited to the workload.

## 10. Batch Execution with PreparedStatement

When writing many rows with the same SQL template, JDBC supports addBatch and executeBatch.

~~~java
String sql = "INSERT INTO audit_events (event_id, event_type) VALUES (?, ?)";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    connection.setAutoCommit(false);

    try {
        for (AuditEvent event : events) {
            ps.setLong(1, event.id());
            ps.setString(2, event.type());
            ps.addBatch();
        }

        int[] counts = ps.executeBatch();
        connection.commit();
    } catch (SQLException e) {
        connection.rollback();
        throw e;
    }
}
~~~

This example demonstrates grouping multiple parameter sets into a batch. Drivers may send batches in various ways: multiple commands, a dedicated batch protocol, or rewriting into multi-row inserts depending on driver and configuration. Do not assume all drivers achieve the same efficiency.

### Splitting Batches into Chunks

An overly large batch can consume driver memory, cause log bursts, and prolong transactions. For large datasets, execute in chunks and commit each chunk if business rules allow.

~~~java
String sql = "INSERT INTO audit_events (event_id, event_type) VALUES (?, ?)";
int batchSize = 500;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        int pending = 0;

        for (AuditEvent event : events) {
            ps.setLong(1, event.id());
            ps.setString(2, event.type());
            ps.addBatch();
            pending++;

            if (pending == batchSize) {
                ps.executeBatch();
                connection.commit();
                pending = 0;
            }
        }

        if (pending > 0) {
            ps.executeBatch();
            connection.commit();
        }
    } catch (SQLException e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
~~~

This is a basic example; the connection closes at the end of the block, and the connection pool must reset transaction state before lending the physical connection again. If the application manages physical connections directly, restore auto-commit state after the transaction ends. If rollback or commit fails and the connection state is indeterminate, do not reuse that connection. Production code must also handle ambiguous commit outcomes caused by connection loss.

### BatchUpdateException and Update Counts

executeBatch can throw BatchUpdateException if part of the batch fails. Update counts may represent affected row counts, SUCCESS_NO_INFO, or EXECUTE_FAILED depending on the driver.

Determine whether the driver continues or halts on the failing element, whether the batch executed partially, and what state the transaction is in. When managing transactions manually, roll back the current chunk on failure and only proceed according to a designed retry policy.

### Batching Does Not Equal an Atomic Transaction

The Batch API groups statement transmission, but atomicity depends on transaction boundaries and the driver/database. If auto-commit is enabled, do not assume the whole batch commits as a single transaction. When all-or-nothing is required for a chunk, manage auto-commit and commit/rollback explicitly.

## 11. Generated Keys and RETURNING

Some INSERTs need to retrieve auto-generated keys. JDBC supports requesting generated keys:

~~~java
String sql = "INSERT INTO customers (name) VALUES (?)";

try (PreparedStatement ps = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {

    ps.setString(1, customerName);
    ps.executeUpdate();

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long customerId = keys.getLong(1);
        }
    }
}
~~~

Support and performance for retrieving generated keys in batches depend on the driver and database. Some engines provide dedicated RETURNING or OUTPUT clauses. When inserting multiple rows and retrieving all keys, verify ordering, key count returned, and accurate mapping back to each input row.

Do not assume keys are returned in batch order unless the driver documentation guarantees it.

## 12. PreparedStatement for Large Read Queries

PreparedStatement is also used for SELECTs. For large results, query execution time is not the only cost; the driver must transfer data over the network, decode values, and manage buffers.

JDBC provides setFetchSize to hint how many rows the driver should fetch at a time:

~~~java
String sql = "SELECT event_id, occurred_at, event_type FROM events " +
             "WHERE tenant_id = ? ORDER BY occurred_at";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setFetchSize(500);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Process each row
        }
    }
}
~~~

Fetch size is a hint; drivers may ignore it or interpret it differently. Some drivers require a server-side cursor or non-auto-commit transaction for streaming to actually take effect. Check the driver documentation.

### Fetch Size Too Small or Too Large

- Too small: excessive round trips and communication overhead.
- Too large: driver buffers too much data in memory and increases heap pressure.
- Appropriate size depends on row width, network latency, row count, and driver buffering behavior.

Do not load an entire ResultSet into a List if the application only needs sequential processing. Keeping a ResultSet open for long periods can also hold cursors, connections, and transactions open; design short lifetimes and close resources promptly.

## 13. Timeouts and Statement Cancellation

JDBC allows setting a query timeout in seconds:

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, tenantId);
    ps.setQueryTimeout(5);
    ps.executeQuery();
}
~~~

This timeout is a JDBC/driver-layer limit; how the query is canceled and when the server stops work depend on the driver and engine. Distinguish:

- Connection timeout: time waiting to acquire or establish a connection.
- Query timeout: time allowed for a statement to execute.
- Lock timeout: time waiting for a lock per database or session settings.
- Socket/network timeout: time waiting on network communication.

A client-side timeout does not prove the server rolled back or did not commit. If a connection drops during commit, the outcome can be ambiguous. Use idempotency keys or state lookup mechanisms to handle retries safely.

## 14. PreparedStatement, Transactions, and Connection Pools

A PreparedStatement exists only within the scope of a Connection. In Java applications, Connections are normally obtained from a DataSource or connection pool.

Typical flow:

~~~text
Request / Job
     |
     v
DataSource.getConnection()
     |
     v
Connection from pool
     |
     v
prepareStatement(SQL)
     |
     v
bind parameters
     |
     v
execute / read ResultSet
     |
     v
close statement and result set
     |
     v
close Connection (return to pool)
~~~

### Do Not Hold Connections When the Database Is Not Needed

If an application acquires a connection and then performs CPU work, calls an external API, or waits on user input, the connection sits occupied while doing no database work. Acquire connections close to query execution and return them immediately upon completion.

### Statement Cache Is Tied to Physical Connections

If a driver caches prepared statements per connection, reuse depends on which physical connection the pool lends out. A request may receive a different connection, so do not assume the same PreparedStatement instance persists across requests.

Some pools support statement caching or integrate with the driver. Avoid enabling redundant caching layers without understanding combined limits and memory usage. Monitor cache hit/miss rates, open cursors, server-side prepared statements, and connection counts.

### Do Not Share Connections Across Concurrent Requests

JDBC Connections are generally not designed to be used concurrently by multiple threads for independent transactions. Scope connections per request/job or transaction; never share Connection and PreparedStatement globally.

## 15. Parameter Names and Named Parameters

Standard JDBC uses positional placeholders `?` in PreparedStatement. Named syntax such as `:customerId` is not part of the standard PreparedStatement API.

Some libraries like Spring JDBC or ORMs provide named parameters and translate them into positional placeholders before sending to the driver. Conceptual example:

~~~sql
SELECT order_id FROM orders WHERE customer_id = :customerId
~~~

The library maps the name customerId to the corresponding bind position. Distinguish library features from standard JDBC, especially when debugging SQL, reading logs, or analyzing execution plans.

## 16. Reading Execution Plans and Measuring Gains

You cannot conclude PreparedStatement is faster simply because code builds fewer strings. Measure across the application, driver, and database layers.

### Application-Side Metrics

- Connection acquisition time from the pool.
- Prepare/execute time.
- Parameter binding and serialization time if measurable.
- Executions per statement.
- Round trips and bytes transferred.
- Batch size and rows per second.
- ResultSet reading time.
- Heap allocation, GC, and active connections.
- Timeouts, retries, and errors by SQL group.

### Database-Side Metrics

- Parse/compile time or prepare counts if exposed by the engine.
- Plan cache hit/miss and prepared statement counts.
- Estimated rows vs. actual rows.
- Index seeks/scans, table scans, and rows read.
- Logical reads, physical reads, and buffer hits.
- CPU time, execution time, and wait events.
- Lock waits, temp spills, and sort/hash memory.
- Commit latency and log flushes on writes.

### PostgreSQL Example

You can inspect a query with specific parameters:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

EXPLAIN ANALYZE executes the query. In production environments, weigh the impact of re-running the query. With server-side prepared statements, PostgreSQL can use custom or generic plans according to version rules; check the actual plan within the same session when investigating.

### SQL Server Example

Actual Execution Plans and Query Store help compare plans, runtime statistics, and parameter-dependent variants. Watch for parameter sniffing, implicit conversions, logical reads, CPU, and duration.

### MySQL Example

EXPLAIN or EXPLAIN ANALYZE depending on version reveals access paths, estimated/actual rows, and iterator timings. Performance Schema and statement digests support analyzing frequency, latency, and prepared statement behavior.

View names, tooling, and visibility depend on version. Refer to documentation for the exact driver and database in use.

## 17. End-to-End Example: Querying Orders by Tenant

Suppose the orders table has 100 million rows with columns order_id, tenant_id, status, created_at, and total_amount. The application frequently queries the 50 newest orders by tenant and status.

Stable SQL:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?
~~~

Java:

~~~java
String sql = "SELECT order_id, created_at, total_amount " +
             "FROM orders " +
             "WHERE tenant_id = ? AND status = ? " +
             "ORDER BY created_at DESC, order_id DESC LIMIT ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {

    ps.setLong(1, tenantId);
    ps.setString(2, status);
    ps.setInt(3, 50);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long orderId = rs.getLong("order_id");
            Timestamp createdAt = rs.getTimestamp("created_at");
            BigDecimal amount = rs.getBigDecimal("total_amount");
            // Map to DTO or process further
        }
    }
}
~~~

An index to evaluate:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC, order_id DESC);
~~~

This index can support both equality predicates and ordering within a tenant/status slice. However, inspect parameter distribution. A small tenant and rare status may produce a different plan than a large tenant and common status.

The example uses LIMIT syntax common in PostgreSQL and MySQL. SQL Server uses TOP or OFFSET/FETCH depending on pagination style; placeholders still bind limit values according to engine syntax.

### How to Evaluate

1. Collect plans and metrics for both small and large tenants.
2. Compare rare vs. common statuses.
3. Inspect actual rows, buffers, rows read, and sorts.
4. Verify bound types match column types.
5. Compare PreparedStatement against the existing call pattern on the same query mix.
6. Measure p50/p95/p99, connection pool waits, and throughput.
7. Evaluate driver plan caching or server-side prepare behavior.
8. Confirm the new index does not add excessive write overhead.

PreparedStatement keeps SQL stable and passes parameters safely; indexes and execution plans determine how efficiently the database reads data.

## 18. Common Mistakes

- **Concatenating values into SQL:** introduces injection risks and generates many distinct SQL texts.
- **Thinking question marks can replace table/column names:** placeholders are only for values.
- **Binding everything with setString:** can cause implicit conversions and alter access paths.
- **Not rebinding all parameters:** stale values may remain on the statement.
- **Sharing a PreparedStatement across threads:** causes races on parameter state and ResultSets.
- **Holding statements/connections too long:** ties up pool and cursor resources.
- **Assuming PreparedStatement always creates a server-side plan:** behavior depends on driver and engine.
- **Assuming a cached plan is always optimal:** skewed data can make reused plans poor.
- **Generating different SQL text per value:** reduces reuse and increases parse/compile cost.
- **Using one placeholder for an IN list:** cannot bind an entire list as a single string.
- **Failing to handle empty lists:** can generate invalid SQL.
- **Using LIKE wildcards without understanding semantics:** binding is safe, yet % and _ remain wildcards.
- **Using overly large batches:** increases memory, logs, transaction duration, and rollback cost.
- **Enabling auto-commit and assuming batches are atomic:** transaction boundaries depend on config and driver.
- **Ignoring BatchUpdateException:** may overlook partial batch execution.
- **Loading huge ResultSets into memory:** causes heap pressure and GC.
- **Picking fetch size without measuring:** too small adds round trips, too large increases memory.
- **Retrying when commit outcome is ambiguous:** can apply operations twice without idempotency.

## 19. Workflow for Adopting PreparedStatement in Java Apps

1. **Define SQL shape:** write stable SQL and extract values into placeholders.
2. **Audit dynamic identifiers:** use allowlists for column names, table names, and sort directions.
3. **Choose bind types:** match SQL types, especially for numbers, decimals, dates/times, and NULLs.
4. **Manage lifecycle:** obtain Connection from DataSource, create PreparedStatement, close ResultSet/statement, and return connection.
5. **Reuse within proper scope:** use one statement for multiple executions of the same SQL within a connection when appropriate.
6. **Evaluate batching:** use addBatch/executeBatch for repetitive writes; size chunks based on transaction duration and commit cost.
7. **Manage transactions:** explicitly define auto-commit, commit, rollback, and checkpoints.
8. **Verify driver behavior:** check server-side prepare, statement caching, batch rewriting, and fetch behavior.
9. **Inspect execution plans:** check cardinality, indexes, implicit conversions, sorts, and actual rows.
10. **Benchmark the workload:** test across multiple parameter groups and concurrency levels.
11. **Monitor production:** watch p95/p99, pool waits, parse/plan rates, I/O, timeouts, and retries.
12. **Tune deliberately:** only adjust caches, batch sizes, fetch sizes, or plan behavior after identifying the bottleneck.

## 20. Verification Checklist

Before promoting a JDBC query to production, confirm:

- SQL uses placeholders for all input values.
- Dynamic identifiers are selected from an allowlist.
- All placeholders are bound before every execution.
- Bind types are compatible with column types.
- SQL NULL is bound with the appropriate type.
- Dates and times follow an explicit time zone convention.
- PreparedStatements are never shared across threads.
- Connections and ResultSets are closed promptly.
- Statements are reused within a reasonable connection scope.
- Driver and pool statement cache settings are well understood.
- Server-side prepare or plan caching is not assumed without verification.
- IN lists, LIKE predicates, and generated keys follow proper semantics.
- Batch sizes and transaction boundaries are appropriate.
- BatchUpdateException, rollback, and retries are handled.
- Query timeouts and network failures have clear policies.
- Execution plans are checked across multiple parameter groups.
- Benchmarks measure latency, throughput, pool waits, CPU, I/O, and p95/p99.
- Logs do not expose sensitive bind parameter values.

## Conclusion

PreparedStatement is the standard JDBC mechanism for separating SQL structure from input data. Bind parameters prevent SQL injection in value positions, keep SQL stable, and give drivers and databases the opportunity to reuse statements or plans. Reuse should happen within an appropriate Connection scope; statements must never be shared concurrently across threads, and all JDBC resources must be closed promptly.

Performance does not come merely from replacing Statement with PreparedStatement. Bind types, drivers, connection pools, server-side preparation, plan caches, parameter distributions, indexes, batching, and fetch sizes all shape outcomes. Measure execution plans alongside application and database metrics, test across diverse parameter groups under representative load, and verify changes improve latency and throughput while preserving correctness, safety, and transaction resilience.
