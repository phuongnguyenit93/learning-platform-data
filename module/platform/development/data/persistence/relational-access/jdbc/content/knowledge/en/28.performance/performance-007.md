# Distinguishing Statement Reuse and Execution Plan Caching in JDBC

## 1. Both Say "Prepare", Yet They Are Not the Same Optimization

When using **JDBC** in a Java application to access a relational database, developers routinely work with `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. Common advice says to **reuse prepared statements to improve performance**. While valid in some cases, this easily leads to the wrong assumption that **creating a `PreparedStatement` means the DBMS caches one execution plan and always reuses that exact plan**.

In reality, at least two distinct questions must be separated:

1. **Application-side statement reuse:** Does the code keep and reuse the same `PreparedStatement` instance within a `Connection` lifecycle, or allocate a new one on every query?
2. **DBMS-side execution plan caching:** Does the DBMS retain the parsed/compiled SQL or data-access plan for subsequent runs? Can it choose a different plan based on statistics, parameter types, or execution cost?

The two mechanisms are related but **not identical**. A driver can submit parameterized queries over the wire without creating a server-side prepared statement. Conversely, a DBMS may reuse a plan for identical SQL text even when the application closed and recreated the JDBC object, depending on the engine and caching policy.

Suppose a business operation must load orders 100 times for different customers. There are two separate goals:

- Avoid repeatedly allocating/preparing statements in Java and the driver when multiple calls run on the **same connection**.
- Reduce parse/plan work on the DBMS if it supports **server prepare** or a suitable **plan cache**.

Measuring query completion time alone cannot tell you which mechanism is active. This lesson clarifies the boundaries between these layers, safe JDBC usage, and how to **verify optimizations with real evidence** instead of assumptions.

## 2. Four Layers Frequently Lumped Together as One "Cache"

| Layer | Object or Mechanism | Typical Scope | Is It an Execution Plan Cache? |
| --- | --- | --- | --- |
| **1. Java application** | Reusing one `PreparedStatement` after changing parameters. | Within an open `Connection` lifecycle, usually one unit of work. | **Not necessarily.** This reuses the JDBC API object and statement state. |
| **2. Client-side driver/pool** | Driver may cache statement metadata or handles after close. | Per driver, physical connection, config, and cache capacity. | **Not necessarily.** Client cache differs from server plan memory. |
| **3. Server-side prepared statement** | DBMS receives prepare protocol command, holding SQL and parameter types. | Typically scoped to server session/connection; varies by DBMS. | May help reuse parse/plan, yet does not guarantee **one fixed plan**. |
| **4. DBMS plan memory** | Cached/compiled execution plan, plan cache, or re-planning. | Governed by engine rules, workload, and cache state. | **Yes, this relates to plans**, though plans can still be evicted, recompiled, or switched. |

A **plan** describes how the DBMS intends to read data: index scan, sequential scan, join algorithm, sort, row estimates, and cost. A **prepared SQL statement** does not imply one permanent plan forever; some DBMSs pick between a **custom plan** for specific parameter values and a reusable **generic plan**.

```mermaid
flowchart TD
    A[Java service] --> B[Java PreparedStatement]
    B --> C[JDBC driver]
    C --> D{Which mechanism does driver use?}
    D --> E[Parameterized query / unnamed statement]
    D --> F[Server-side prepared statement]
    E --> G[DBMS parser and optimizer]
    F --> G
    G --> H[Execution plan: select or reuse]
    H --> I[Execute, return ResultSet]
    I --> A
```

**What is standard JDBC?** `Connection.prepareStatement(sql)` creates a `PreparedStatement` to send SQL with placeholders. JDBC **does not require all drivers and DBMSs to share the same plan-caching algorithm**, server-prepare threshold, or cache-invalidation rules. Separate API contracts from internal optimizations.

## 3. Separating Prepare, Execute, and Fetch Costs

A JDBC query incurs several cost stages. The table below is a measurement model, **not a guarantee that every driver executes steps strictly in this order**:

| Stage | Example Operations | Possible Costs |
| --- | --- | --- |
| **Borrow connection** | `dataSource.getConnection()` | Pool waiting, validation, possibly creating a new physical connection. |
| **Create statement** | `connection.prepareStatement(sql)` | Java allocation; some drivers contact the server immediately or defer. |
| **Bind parameters** | `setLong()`, `setString()`, `setObject()` | Type conversion, serialization, updating binding state. |
| **Execute** | `executeQuery()` or `executeUpdate()` | Round-trip, parse, plan selection/creation, execution, and lock waits. |
| **Fetch and map** | `ResultSet.next()` and getters | Reading rows over network, decoding types, creating Java objects. |
| **Cleanup** | `ResultSet.close()`, `PreparedStatement.close()` | Releasing statement resources; driver/pool may cache part of it. |
| **Return connection** | `Connection.close()` with pooling | Returning logical handle; physical connection may remain in pool. |

If SQL execution takes 500 ms scanning millions of rows, shaving a few microseconds off statement allocation will not fix the main bottleneck. Conversely, for ultra-short queries invoked at very high frequency, parse overhead, round-trips, and driver work can become significant.

**Distinguish what you time:** measuring from `getConnection()` until `ResultSet` is exhausted yields **client end-to-end latency**, not execution-plan compile time alone. Determining whether the DBMS reuses plans or replans requires DBMS-specific tools/metadata and controlled experiments.

## 4. Example SQL: One Query Shape, Multiple Parameter Sets

Suppose the application uses this PostgreSQL table:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

CREATE INDEX idx_orders_customer_status_time
    ON sales_orders (
        customer_id, status, created_at DESC, order_id DESC
    );
```

A service loads recent orders using the same SQL shape with varying `customer_id` values:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = ?
  AND status = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

The three `?` markers are **data parameters**, not slots for table names, column names, or SQL keywords. With the same query shape, you can bind:

| Execution | `customer_id` | `status` | `LIMIT` |
| --- | ---: | --- | ---: |
| 1 | 42 | `PAID` | 10 |
| 2 | 57 | `PAID` | 10 |
| 3 | 99 | `CANCELLED` | 10 |

Parameterization is essential for **correctness and security** (preventing user data from turning into SQL syntax). It also enables engines to reuse parsed SQL or plans where supported. However, **parameterization does not guarantee** low execution cost or identical index usage across runs: selectivity for `customer_id` and `status` can differ drastically.

## 5. Reusing One `PreparedStatement` on the Same `Connection`

This is **statement reuse in the literal Java-layer sense**. A method borrows a connection from `DataSource`, prepares `PreparedStatement` once, rebinds parameters, and executes multiple times:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class OrderReadService {
    private final DataSource dataSource;

    public OrderReadService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record OrderSummary(
        long orderId, Instant createdAt, BigDecimal totalAmount
    ) {}

    public Map<Long, List<OrderSummary>> latestOrders(
            List<Long> customerIds, String status, int maxPerCustomer)
            throws SQLException {
        Objects.requireNonNull(customerIds, "customerIds");
        if (status == null || status.isBlank()) {
            throw new IllegalArgumentException("Invalid status");
        }
        if (maxPerCustomer < 1 || maxPerCustomer > 100) {
            throw new IllegalArgumentException(
                "maxPerCustomer must be in range 1..100");
        }

        List<Long> ids = List.copyOf(customerIds);
        for (long id : ids) {
            if (id <= 0) {
                throw new IllegalArgumentException("Invalid customerId");
            }
        }

        String sql = """
            SELECT order_id, created_at, total_amount
            FROM sales_orders
            WHERE customer_id = ? AND status = ?
            ORDER BY created_at DESC, order_id DESC
            LIMIT ?
            """;

        Map<Long, List<OrderSummary>> results = new LinkedHashMap<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            // One PreparedStatement, multiple bind/execute cycles.
            for (long customerId : ids) {
                statement.clearParameters(); // Guard against stale bindings.
                statement.setLong(1, customerId);
                statement.setString(2, status);
                statement.setInt(3, maxPerCustomer);

                List<OrderSummary> orders = new ArrayList<>();
                try (ResultSet rows = statement.executeQuery()) {
                    while (rows.next()) {
                        orders.add(new OrderSummary(
                            rows.getLong("order_id"),
                            rows.getTimestamp("created_at").toInstant(),
                            rows.getBigDecimal("total_amount")
                        ));
                    }
                }

                results.put(customerId, List.copyOf(orders));
            }
        }
        return Collections.unmodifiableMap(results);
    }
}
```

Usage with a configured `DataSource`:

```java
OrderReadService service = new OrderReadService(dataSource);
Map<Long, List<OrderReadService.OrderSummary>> byCustomer =
    service.latestOrders(List.of(42L, 57L, 99L), "PAID", 10);

byCustomer.forEach((customerId, orders) ->
    System.out.println(customerId + " -> " + orders.size() + " orders"));
```

**Performance and safety notes:**

- `connection.prepareStatement(sql)` is called **once**; the same object executes repeatedly on the **same connection** with different parameter sets.
- Every iteration binds **all three `?` placeholders**. `clearParameters()` is a defensive guard, not `clearBatch()`. This example **does not use batching**: each `executeQuery()` produces its own `ResultSet`.
- `ResultSet` is **closed before the next execution**. Never leave a `ResultSet` open while changing parameters and re-executing the same statement.
- `PreparedStatement` and `Connection` close via `try-with-resources`; with a pool, `close()` normally returns the logical handle to the pool.
- The service does not store `PreparedStatement` in a field or singleton, nor share one instance across threads. A statement belongs to a specific connection and execution state.
- Mapping builds a small `List` per customer due to `LIMIT`; without a limit, data transfer back to Java could outweigh any statement reuse gain.
- The SQL has an illustrative index, though real performance still depends on statistics and data distribution.

**Pay attention:** this code runs **N `SELECT` statements for N customers**. Reusing the statement does not eliminate **N round-trips and executions**. If `customerIds` holds thousands of entries, writing a set-based query, join, window function, or another business-appropriate read pattern may outperform looping N times. That is the difference between **JDBC micro-optimization** and **overall query design**.

## 6. When Should You Create a Fresh `PreparedStatement`?

Object reuse makes sense only across **multiple executions on an open connection** within the same unit of work. In an API request running just one `SELECT`, this pattern is completely appropriate:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         "SELECT total_amount FROM sales_orders WHERE order_id = ?")) {

    statement.setLong(1, orderId);
    try (ResultSet rows = statement.executeQuery()) {
        if (rows.next()) {
            BigDecimal amount = rows.getBigDecimal(1);
            // Process result; do not retain rows beyond try block.
        }
    }
}
```

Each request may construct a new `PreparedStatement`, while the driver can **cache statement metadata or perform server preparation according to its policy**, and the DBMS may maintain a plan cache. Never break transaction boundaries or share a global statement object just to "avoid preparing".

**Do not** store a `PreparedStatement` in a `static` field or singleton shared across pooled requests: it is tied to one connection, holds mutable parameters and execution/`ResultSet` state, and is unsafe for concurrent sharing. Once a connection returns to the pool, an old statement handle is no longer safe for another request.

## 7. Driver-Side Statement Caches and Connection Pools

Some JDBC drivers support **statement caching** or **prepared statement caching**. Depending on the driver, `PreparedStatement.close()` may place internal statement state/handles into a cache for reuse when a subsequent compatible `prepareStatement(sql)` call arrives.

Distinguish clearly:

- **Connection pool** holds and reuses *physical connections*. Some pools **do not cache `PreparedStatement`s themselves** because drivers handle it better; never assume every pool has a statement cache.
- **Driver-side statement cache** is often scoped per **physical connection**. Two connections in the same pool do not necessarily share the same prepared statement handle.
- **Server-side prepared statements** may be created only after a SQL shape runs a threshold number of times, or according to driver configuration. Drivers may not create server-side statements for every `PreparedStatement`.
- **Server plan cache** is an engine mechanism with its own scope, lifetime, and eviction rules, distinct from the driver's cache.

Suppose a pool has 10 physical connections and each runs a query 10 times. A per-connection cache can hold up to **10 entries for the same SQL shape**, or entries created at different times. Never divide "app ran SQL 100 times" into concluding "the server planned it exactly once".

### Cache Keys Can Differ

SQL text alone is not always the whole cache key. Caches and optimizers may also consider:

| Factor | Why It Affects Caching or Plans |
| --- | --- |
| SQL text and normalization | Whitespace, structure, literals, aliases, or driver SQL rewriting can alter the key. |
| Parameter types | `BIGINT` differs from `VARCHAR`; JSON/UUID types may need different casts or plans. |
| Current database/schema | Identical table names in different schemas resolve to different objects. |
| Session settings | Search path, privileges, optimizer knobs, timezone, or engine session properties. |
| DDL or statistics changes | New indexes, table alterations, or updated statistics can invalidate old plans. |
| Connection/session state | Closing physical sessions, transaction pooling, or failover drops server prepared statements. |

Practically, **caches are not free**: each entry consumes client/server memory and handles. Overly large caches across many connections strain resources; tiny caches suffer *churn* and lose reuse benefits. Do not blindly raise all cache limits just because one query is slow.

### Using a Pool Differs from Keeping Statements Alive

In web applications, the standard pattern is:

```text
Request A:
  acquire Connection from DataSource
    -> create PreparedStatement
    -> bind / execute / read ResultSet
    -> close statement
  -> close logical Connection (return to pool)

Request B:
  acquire Connection from DataSource
    -> create new PreparedStatement at JDBC API
       (driver may reuse internals on cache hit)
    -> execute / close
  -> return connection to pool
```

Never carry a closed statement from Request A into Request B. To verify whether caching actually works, inspect **driver and DBMS mechanisms/metrics**, rather than counting Java `new` calls or proxy connection identities.

## 8. Server-Side Prepare: PostgreSQL Example

PostgreSQL lets you create a session-scoped prepared statement via the SQL `PREPARE` command. This is an **example for observing the DBMS concept**, not a manual SQL step required when using JDBC `PreparedStatement`:

```sql
-- Run these statements in the SAME PostgreSQL session.
PREPARE recent_orders(bigint, varchar, integer) AS
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = $1 AND status = $2
ORDER BY created_at DESC, order_id DESC
LIMIT $3;

EXECUTE recent_orders(42, 'PAID', 10);
EXECUTE recent_orders(57, 'PAID', 10);
EXECUTE recent_orders(99, 'CANCELLED', 10);

-- Inspect statements in the current session.
SELECT name, statement, parameter_types, from_sql
FROM pg_prepared_statements
WHERE name = 'recent_orders';

DEALLOCATE recent_orders;
```

Explanation:

- `PREPARE` registers a named SQL statement and parameter types in the **current PostgreSQL session**.
- `EXECUTE` supplies parameter values for that prepared statement.
- `pg_prepared_statements` shows prepared statements **still active in the session visible to the running query**, not a cluster-wide inventory across all sessions.
- `DEALLOCATE` releases the named prepared statement. Recreating `recent_orders` in the same session without deallocating first can raise a duplicate-name error.

**Keep the two syntaxes separate:** in Java, `connection.prepareStatement("... WHERE customer_id = ?")` uses JDBC `?` markers. In the PostgreSQL SQL `PREPARE` statement above, parameters appear as `$1`, `$2`, `$3`. **Do not replace JDBC `?` with `$1` in Java code** just because you target PostgreSQL; the driver handles the wire protocol and server-side parameter representation.

The pgJDBC driver can use PostgreSQL's protocol-level prepare/bind/execute flow and has settings controlling when it switches to server-side prepares. Calling `Connection.prepareStatement()` **once** does not guarantee an immediate named prepared statement like SQL `PREPARE`; details depend on **driver version, prepare threshold, SQL kind, and connection config**.

### Server Prepared Statement Does Not Mean a Fixed Plan

PostgreSQL may choose a **custom plan** for specific bind values or a reusable **generic plan** across executions. Which one is chosen depends on planning policies and runtime conditions. `PREPARE` fixes the statement and parameter types, **not that the optimizer will never re-plan**.

To inspect the execution plan for an `EXECUTE` call in a test environment:

```sql
PREPARE recent_orders(bigint, varchar, integer) AS
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = $1 AND status = $2
ORDER BY created_at DESC, order_id DESC
LIMIT $3;

EXPLAIN (ANALYZE, BUFFERS)
EXECUTE recent_orders(42, 'PAID', 10);

EXPLAIN (ANALYZE, BUFFERS)
EXECUTE recent_orders(57, 'PAID', 10);

DEALLOCATE recent_orders;
```

`EXPLAIN ANALYZE` **executes the `SELECT`** to measure it, so use appropriate data and permissions. It reveals the plan and execution stats; **two identical-looking plans do not prove a plan cache hit**, and two different plans may reflect smart parameter-based choices by the optimizer. Different PostgreSQL versions expose different plan statistics fields; avoid depending on unverified system columns.

On other DBMSs, `PREPARE`/`EXECUTE` syntax, plan lifetimes, and diagnostic views differ. Never copy `pg_prepared_statements` to SQL Server, Oracle, or MySQL assuming it is a portable JDBC feature.

## 9. "Parameter Sniffing" and Cases Where Plan Caching Slows Queries Down

**Reusing a single plan** is not always beneficial. Suppose `sales_orders` has two customers:

| Customer | Rows matching `status = 'PAID'` | Characteristic |
| --- | ---: | --- |
| A | 5 | Highly selective query. |
| B | 5,000,000 | Query may need to read huge volumes. |

A plan optimized for one parameter set can be poor for another. DBMSs differ in statistics and plan-selection rules. The term **parameter sniffing** is commonly used when an optimizer inspects initial parameter values to compile a plan that later gets reused for very different values.

In PostgreSQL, it is more accurate to speak of **generic plans** vs. **custom plans**; a generic plan can work well for typical values while struggling on skewed distributions. In other DBMSs, terminology and tuning knobs differ.

Common symptoms during performance investigation:

- Identical SQL shows huge latency variance across parameter sets.
- Index scan, sequential scan, join strategy, or cardinality estimates differ.
- After updating statistics, adding indexes, or recompiling, plans and latencies shift.
- "Warm-up" speeds up SQL without proving the cause was plan caching; DBMS/OS data caches may also have warmed up.

**How to handle it:** inspect plans and runtime stats across **multiple representative parameter groups**, verify indexes and data distribution, and only then tune queries, statistics, or DBMS plan policies. Never pin every query to a fixed plan or flip a global driver flag without measuring.

## 10. Statement Reuse Does Not Replace Good Query Design

Two distinct optimization tracks may both be necessary:

| Real Problem | Does Reusing `PreparedStatement` Help? | Often More Effective Action |
| --- | --- | --- |
| Many calls to identical SQL on one connection | Can cut client/driver allocation/prepare cost. | Scope reuse to unit of work; review driver cache if needed. |
| SQL lacks index, scans millions of rows | Usually does not fix the main cause. | Add right index, refine filters, `EXPLAIN`, avoid `SELECT *`. |
| Single request executes N+1 queries | Does not remove N round-trips. | Redesign as set-based query, join, or batch fetch. |
| Huge result builds million-element `List` | Does not shrink returned payload. | Paginate, use streaming/suitable fetch size, limit columns. |
| Multi-row `INSERT`/`UPDATE` | Reuse eases repeated binding, yet still sends many commands. | `addBatch()`/`executeBatch()` if driver helps, clear transactions. |
| Pool starved, many requests waiting to borrow | Does not address directly. | Shorten connection hold time, optimize queries, balance pool/DBMS. |
| Reused plan fits one parameter group poorly | Can actually slow down if engine keeps an ill-fitting plan. | Inspect plans across parameter distribution, stats, DBMS options. |
| SQL parsing/planning costly for tiny queries | Can help indirectly via server prepare / plan cache. | Verify driver/server behavior and measure CPU/planning time. |

With `PreparedStatement`, **never confuse `SELECT` reuse with batching**. `addBatch()` is intended for DML statements, and you should not assume bundling multiple `executeQuery()` calls into a batch is standard JDBC for collecting multiple `ResultSet`s. To load many customers at once, use set-based queries or grouped reads when schema/DBMS allow.

## 11. Java Experiment: Creating a Statement Every Time vs. Reusing One Object

To isolate Java/driver statement creation cost, keep everything else equal: **same SQL, same physical connection, same parameter sequence, same full `ResultSet` consumption**, varying only whether `PreparedStatement` is allocated and closed per call.

Java 17+ test-environment sample:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class StatementReuseExperiment {
    private static final String SQL = """
        SELECT order_id
        FROM sales_orders
        WHERE customer_id = ? AND status = ?
        ORDER BY created_at DESC, order_id DESC
        LIMIT 1
        """;

    private StatementReuseExperiment() {}

    public static long newStatementForEveryCall(
            Connection connection, long[] ids) throws SQLException {
        long checksum = 0L;

        for (long id : ids) {
            try (PreparedStatement ps = connection.prepareStatement(SQL)) {
                ps.setLong(1, id);
                ps.setString(2, "PAID");

                try (ResultSet rs = ps.executeQuery()) {
                    if (rs.next()) {
                        checksum += rs.getLong(1);
                    }
                }
            }
        }
        return checksum;
    }

    public static long reuseOneStatement(
            Connection connection, long[] ids) throws SQLException {
        long checksum = 0L;

        try (PreparedStatement ps = connection.prepareStatement(SQL)) {
            for (long id : ids) {
                ps.clearParameters();
                ps.setLong(1, id);
                ps.setString(2, "PAID");

                try (ResultSet rs = ps.executeQuery()) {
                    if (rs.next()) {
                        checksum += rs.getLong(1);
                    }
                }
            }
        }
        return checksum;
    }
}
```

To execute one trial, the caller creates `long[] ids` and borrows a connection:

```java
try (Connection connection = dataSource.getConnection()) {
    long[] ids = {42L, 57L, 99L, 42L, 57L, 99L};

    // Run dedicated warm-up before taking official measurements.
    StatementReuseExperiment.reuseOneStatement(connection, ids);
    StatementReuseExperiment.newStatementForEveryCall(connection, ids);

    long t0 = System.nanoTime();
    long reused = StatementReuseExperiment.reuseOneStatement(
        connection, ids);
    long reuseNanos = System.nanoTime() - t0;

    long t1 = System.nanoTime();
    long created = StatementReuseExperiment.newStatementForEveryCall(
        connection, ids);
    long createNanos = System.nanoTime() - t1;

    if (reused != created) {
        throw new IllegalStateException("Both approaches returned mismatched results");
    }
    System.out.printf(
        "reuse=%d ns, create-each-time=%d ns%n",
        reuseNanos, createNanos);
}
```

**Do not treat a single measurement like this as a reliable benchmark.** Run order can favor whichever runs second due to JIT, data caches, connection warm-up, prepared statement caches, and network effects. Six IDs are also far too few for production conclusions. For serious testing:

1. Use representative datasets and parameter distributions in an isolated environment.
2. Keep SQL, transaction, connection, isolation, and `ResultSet` consumption identical.
3. Warm up thoroughly, run many rounds, and **alternate order** between rounds.
4. Measure median and tail latencies; monitor CPU, network, and DB planning/execution time.
5. Also benchmark with **driver statement cache toggled on/off if supported**, and compare. Never equate every difference with server plan caching.
6. Verify identical checksums or outputs so you never mistake accidentally skipping results for an optimization.

The simple snippet above measures **client-side end-to-end operation latency**, including SQL and round-trips. It **does not isolate** DBMS planning time. Evaluating plan caching requires database-side visibility (section 12).

## 12. How to Measure What Is Actually Being Reused

A practical performance workflow combines at least three vantage points:

| Vantage Point | What to Record | What Cannot Be Concluded Alone |
| --- | --- | --- |
| **Java application** | Counts of `prepareStatement()`, `executeQuery()`, pool borrow time, end-to-end latency, rows read. | That the DBMS definitely reused an execution plan. |
| **JDBC driver/pool** | Statement cache enabled/disabled if supported, server prepare counts, cache hits/misses, or protocol logs. | That a client cache hit guarantees a DBMS plan cache hit. |
| **DBMS** | Plan/parse metrics, `EXPLAIN` plans, execution counts, planning time, per-SQL/session stats. | That lower planning time is the sole cause of lower request latency. |

In PostgreSQL you can use:

- `EXPLAIN (ANALYZE, BUFFERS)` on representative queries, checking scan type, estimated/actual rows, buffer usage, and execution time.
- `EXPLAIN ... EXECUTE prepared_name(...)` when testing a SQL prepared statement in the **same session**.
- `pg_prepared_statements` to list active statements in the test session. It is not a cluster-wide plan summary across all connections.
- Statistics extensions like `pg_stat_statements` **when installed and properly configured**, to track workload by SQL shape; planning-time tracking depends on version and settings.

On other DBMSs, inspect vendor-specific stats for parse count, plan compilation, execution count, buffer reads, recompiles/invalidations, and query latency. Never assume metrics share identical names or semantics across vendors.

### Distinguish Data Caching from Plan Caching

Latency often drops after the first call because **data pages entered the buffer pool**, OS page cache warmed, JIT compiled hot paths, or a connection already existed. That does not prove plan caching kicked in. When comparing "slow 1st run, fast 2nd run", check:

- Did the first call open a new physical connection?
- Did disk buffer reads drop on subsequent runs?
- Did the server actually re-plan or switch between generic/custom plans?
- Were SQL text, parameters, statistics, and transaction states identical?
- Did returned row counts, lock contention, or background DBMS load change?

A measurement is useful only when **hypothesis**, methodology, and confounding variables are clear.

## 13. Common Design Mistakes

| Misconception | Consequence | Fix |
| --- | --- | --- |
| Calling `prepareStatement()` guarantees DBMS caches one plan forever. | Misidentifies cost sources; cache tuning falls short. | Verify driver/server prepare and plan metrics separately. |
| Making `PreparedStatement` `static` across all requests. | Unsafe sharing of binding state and connections. | Scope reuse to one connection/unit of work; rely on pooling properly. |
| Leaving a `ResultSet` open while calling `executeQuery()` again on the same statement. | Previous `ResultSet` may close/invalidate; broken lifecycle. | Finish reading and close `ResultSet` before next execution. |
| Failing to rebind all parameters on reuse. | Stale values from prior execution leak into next query. | Bind every position, handle SQL `NULL` explicitly. |
| Assuming the connection pool automatically caches statements. | Tunes the wrong layer, wastes memory, or misses driver features. | Check exact pool/driver docs and verify metrics. |
| Building SQL by concatenating literals instead of placeholders. | SQL injection risk and ever-changing SQL text shapes. | Use `PreparedStatement` and bind values with consistent types. |
| Optimizing prepare before reading `EXPLAIN`. | Misses full table scans or missing indexes. | Measure the biggest bottleneck and optimize queries first. |
| Measuring only the second run and calling it a "plan cache hit". | Confuses data cache/JIT/connection warm-up with plan reuse. | Measure across multiple rounds, separating planning/execution/fetch. |
| Globally toggling server prepare without measuring. | May speed up one query while hurting others. | Test diverse SQL and parameter distributions before/after. |
| Forcing reuse of one generic plan for skewed data. | Plan can perform poorly for other parameter groups. | Inspect custom/generic plans and real statistics. |
| Running N+1 `SELECT`s in a loop and assuming reuse makes it optimal. | N round-trips still remain. | Redesign as set-based or grouped queries. |
| Leaving `PreparedStatement` unclosed to "keep it cached longer". | Leaks statement/result-set handles and pins connections. | Close promptly; let driver/pool manage internal caching. |
| Believing cached plans survive reconnect/failover. | Missing-statement errors or reset plans. | Understand session scope; handle reconnects and invalidation. |

## 14. Checklist Before Tuning Statement/Plan Caching

1. **Define the goal.** Are you reducing parse/plan CPU, cutting round-trip latency, boosting throughput, or speeding up row reads?
2. **Establish a baseline.** Capture p50/p95/p99 latency, pool wait, execute/fetch durations, row counts, and query plans.
3. **Audit SQL first.** Parameterized SQL, consistent bind types, right indexes; never tune caching for a query doing unintended table scans.
4. **Check reuse scope.** Do multiple executions share one connection, or does each request run one SQL and return its connection immediately?
5. **Check the driver.** Does it offer statement caching, server prepare, activation thresholds, or special transaction/session rules?
6. **Check the pool/DB proxy.** Are physical connections reused? Does transaction pooling/proxying affect session state and server prepares?
7. **Inspect DBMS behavior.** Where does the plan cache live, when are plans evicted/replanned, and are generic/custom plans involved?
8. **Test multiple parameter profiles.** Are there highly selective and low-selectivity inputs? Does one shared plan hurt one group?
9. **Test under realistic load.** Warm up, run multiple rounds, alternate order, and monitor CPU, memory, connections, and plan metrics.
10. **Verify lifecycle and thread safety.** Never share statements across threads, close `ResultSet`/statement, never keep handles past connection return.
11. **Monitor post-deploy.** Watch for plan regressions, cache churn, post-reconnect errors, statistics shifts, and driver/DBMS upgrades.

## 15. Key Takeaways

**Statement reuse** means reusing the same `PreparedStatement` to bind and run multiple parameter sets within a `Connection` scope, or letting the driver cache internals across close/create calls. **Execution plan caching** is separate: the DBMS may prepare, reuse, switch, or evict plans according to session state, parameters, statistics, and optimizer policy. There is no mandatory one-to-one mapping between a Java object and a server-side plan.

In **JDBC** applications, prioritize parameterized SQL, clean resource lifecycles, clear transactions, and sound query plans. Only introduce or tune statement/plan caching after separating **statement creation cost**, **planning cost**, **execution cost**, and **`ResultSet` reading cost** on your exact driver, pool, and DBMS. A repeatable, verified optimization that preserves correctness always beats assuming "prepare once caches the plan forever".
