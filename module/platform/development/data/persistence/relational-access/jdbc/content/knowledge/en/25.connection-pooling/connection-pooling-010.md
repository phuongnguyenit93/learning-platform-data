# Managing `PreparedStatement` Cache and Resource Limits in a JDBC Connection Pool

In a Java application using JDBC, a parameterized query is usually executed through a `PreparedStatement`: create a statement from SQL with `?` placeholders, bind parameters, call `executeQuery()` or `executeUpdate()`, and then close the statement. When the same SQL template is repeated thousands of times, preparing the statement can introduce extra SQL parsing, server round trips, or object allocation overhead. Some **JDBC drivers** and **connection pools** provide a *prepared-statement cache* to reuse part of that preparation work.

However, caching is not free. Each entry can retain metadata, driver-side memory, a database-side handle, or session-bound resources. If a pool has many connections and each connection maintains a large cache, total resource consumption can grow very quickly. Therefore, the right question is not merely **“should caching be enabled?”** but **“at which layer is caching done, how many entries, per which connection, and when are resources freed?”**.

This lesson belongs to the **Connection Pooling** chapter of the **JDBC** module, focusing on managing `PreparedStatement` caches and resource limits. Examples use standard `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, `SQLException`, and parameterized SQL; specific cache option names must be looked up for the deployed driver/pool, as there is no unified JDBC API for them.

After this lesson, you will be able to:

- Distinguish caching at the **driver**, **connection pool**, and **database server**.
- Understand why statements are typically bound to a **physical connection**, and cannot be shared arbitrarily across requests.
- Write JDBC code that closes statements properly even when caching is enabled.
- Calculate resource budgets based on connection count, cache capacity, and application instance count.
- Reduce distinct SQL templates to improve reusability while staying safe against SQL injection.
- Monitor cache hits/misses, connection counts, and DB resources, and detect actual leaks.
- Choose configurations, test procedures, and remedies when caching causes errors or yields no benefit.

## 1. Why Does the Same SQL Statement Get Prepared Repeatedly?

Consider a frequently called query:

```sql
SELECT account_id, display_name, active
FROM customer_account
WHERE account_id = ?;
```

On the first call, the application binds `account_id = 10`; on the next call, `account_id = 20`. **The SQL structure is identical**, differing only in the value passed through the placeholder.

```text
Request A                          Request B
   |                                  |
setLong(1, 10)                   setLong(1, 20)
   |                                  |
PreparedStatement                PreparedStatement
   |                                  |
   +------- Same SQL template --------+
                      |
             Driver / pool / DB
                      |
             May reuse preparation
                    work
```

Depending on the system, preparation can involve syntax parsing, parameter description, creating a server-side statement handle, or choosing an execution plan. **Not every `prepareStatement()` call creates a prepared statement on the server**, and caching does not guarantee a query plan will be reused forever: the driver may prepare client-side, the DB may use its own plan cache, or plans may be invalidated when schemas or execution conditions change.

`PreparedStatement` is first and foremost a tool for **parameterizing and executing SQL safely**. Caching is an optional optimization; SQL must still run correctly when caching is disabled or unsupported.

### Workload Characteristics Suitable for Caching

| Workload Characteristic | Meaning for Caching |
| --- | --- |
| Repeating a small set of SQL templates with different parameter sets | High potential for reuse |
| Each request generates completely different SQL | Prone to cache misses and evicting older entries |
| Queries with very long execution times | Preparation cost may be tiny compared to execution cost |
| Many short queries called continuously | Preparation overhead may be significant; measure it |
| Many physical connections in the pool | Each connection may need to prepare/cache the same SQL template separately |
| DB limits statement/handle counts per session | A large cache can exhaust resources even with few requests |

Do not enable caching simply because “every JDBC app needs it.” If the driver and server already optimize preparation well enough, the extra benefit of pool-level caching may be outweighed by memory cost and operational complexity.

## 2. Three Layers Often Confused as One Cache

The term *prepared-statement cache* can refer to very different mechanisms:

| Layer | What Can It Cache? | Typical Scope | Who Configures It? |
| --- | --- | --- | --- |
| **JDBC driver** | SQL parse info, parameter metadata, prepared statement handles per connection | Usually per physical connection; driver-dependent | Driver properties or driver `DataSource` |
| **Connection pool** | Statement wrappers or objects returned for reuse, if the pool supports this feature | Usually bound to a physical connection in the pool | Pool configuration, if supported |
| **Database server** | Session-bound prepared statements, parsed statements, or execution plans | May be per session, database, or shared plan cache depending on DB | DB configuration and driver protocol |

**Do not equate these three layers.** A driver may cache prepared handles while the pool has no statement cache; a DB may have a plan cache even when the application has no prepared-statement cache enabled; a pool may cache Java-side objects while the server holds no corresponding handle.

```text
Java Application
    |
    | DataSource.getConnection()
    v
Connection pool
    |   physical connection #1 ---- Driver cache #1 ---- DB session #1
    |   physical connection #2 ---- Driver cache #2 ---- DB session #2
    |   physical connection #3 ---- Driver cache #3 ---- DB session #3
    |
    v
Application borrows logical Connection
    |
    +-- prepareStatement(SQL) -> reuse if mechanism supports
    +-- statement.close()     -> release or return to cache
    +-- connection.close()    -> return connection to pool
```

The diagram shows a **common pattern**, not an exact description of every product. Some pools do not implement statement caching; some drivers use a different cache scope; some DBs share plans across sessions. Verify which components are **actually** enabled in your system before measuring or changing settings.

### Do `Connection.close()` and `PreparedStatement.close()` Still Matter?

**Yes.** Under the JDBC contract, application code must close the resources it owns. When using a pool, `Connection.close()` on a logical connection usually returns the physical connection to the pool instead of closing the socket immediately. When using a statement cache, `PreparedStatement.close()` allows the driver/pool to return eligible statements to the cache, or actually close resources if uncached.

Applications **must not rely on internal behavior** to skip `close()`. Failing to close `PreparedStatement` can keep the statement borrowed, keep `ResultSet`/cursors open, or exhaust resource limits. Caching is not a fix for leaks.

## 3. Caching Is Typically Bound to a Physical Connection

In many DBs and drivers, prepared statements or server-side handles belong to **one physical session/connection**. If a pool has three physical connections and all three execute the same SQL, each connection may prepare or cache its own copy of that SQL. You cannot assume a statement created on connection A will be reused on connection B.

Example:

```text
Pool size = 3

Connection A: cache [SELECT by id, UPDATE status]
Connection B: cache [SELECT by id]
Connection C: cache [SELECT by email, INSERT account]

Total held entries = 2 + 1 + 2 = 5
```

Entries are not necessarily distributed evenly. A request landing on connection B may suffer a cache miss even though that SQL is already cached on connection A. Likewise, when a physical connection is evicted by the pool due to max lifetime, network failure, or config change, cached entries bound to that connection normally become invalid and must be re-prepared on the new connection.

**Design consequence:** do not store `PreparedStatement` as a `static` field or singleton shared across threads. It is tied to a `Connection`, holds parameter and result state, and has no guarantee of thread-safe concurrent use. A `DataSource`/pool can be shared across requests; **statements are created and closed within the scope of an operation or a single connection borrow**.

### Caching vs. Manual Reuse Within One Method

Manual reuse:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(SQL)) {

    for (long id : ids) {
        statement.setLong(1, id);
        try (ResultSet rs = statement.executeQuery()) {
            // Finish reading ResultSet before changing parameters and running next.
        }
    }
}
```

In this example, one `PreparedStatement` object is reused **within a single connection borrow**. This is a valid optimization even when caching is disabled. By contrast, driver/pool *statement caching* relates to **a subsequent call** being able to create a statement from the same SQL and reuse preparation work after the old statement has been closed or returned to the cache.

Do not keep statements alive inside a service across requests just to avoid calling `prepareStatement()`. Doing so extends connection ownership, complicates concurrency control, and breaks the return-to-pool model.

## 4. Stable SQL Templates Determine Cache Hit Rate

Caches usually identify entries from the prepared SQL and related attributes. **Parameter values are never a reason to create a new SQL template**.

```java
// PREFER: Fixed SQL, data bound through placeholders.
String sql = "SELECT account_id FROM customer_account WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, requestedEmail);
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

Compared to:

```java
// AVOID: Concatenating data into SQL, harming reuse and risking SQL injection.
String sql = "SELECT account_id FROM customer_account WHERE email = '"
        + requestedEmail + "'";
```

In the flawed example, each email produces a different SQL string and data is no longer parameterized. **A prepared-statement cache does not make string-concatenated SQL safe.** Using `PreparedStatement` properly is a security requirement independent of cache performance.

### Cache Keys Are Not Just the SQL String in Every Driver

Depending on the driver/pool, cache keys may also depend on:

- Statement type and `prepareStatement` overload, e.g., whether `RETURN_GENERATED_KEYS` is requested.
- `ResultSet` type, concurrency, holdability, or related statement attributes.
- Catalog, schema, session context, query options, or parameter types the driver needs to distinguish.
- How SQL is normalized (or **not** normalized), including whitespace and comments.

Therefore, do not assume two SQL strings differing only in whitespace definitely share a cache entry. If a repository generates SQL automatically, keep formatting consistent rather than building an ad-hoc SQL normalizer that risks altering literals or comments. Differences in schema, permissions, or session state can also make reusing a statement invalid.

### Dynamic `IN` Lists and SQL Template Explosion

Example:

```sql
SELECT account_id, display_name
FROM customer_account
WHERE account_id IN (?, ?, ?);
```

If an application generates one `?` per ID, lists of 1 ID, 2 IDs, 3 IDs... can produce **many distinct SQL templates**. Besides cache misses, overly long lists can exceed DB parameter or statement-size limits. You can consider:

- Splitting queries into controlled-length templates or small pages.
- Using array parameters, table-valued parameters, or temporary tables **when supported by the DB/driver**.
- Choosing a different query form if thousands of IDs must be handled, after measuring real costs.

Do not pad `?` placeholders by inserting dummy values that could alter results. Nor can `?` be used to pass **table names or column names**: placeholders only represent data values, not SQL structural elements. For dynamic SQL identifiers, use an explicit allowlist.

## 5. JDBC Repository Example That Works With Caching Enabled or Disabled

To see resource boundaries, consider an illustrative table:

```sql
CREATE TABLE customer_account (
    account_id    BIGINT PRIMARY KEY,
    display_name  VARCHAR(120) NOT NULL,
    email         VARCHAR(255) NOT NULL,
    active        BOOLEAN NOT NULL
);
```

Exact `BOOLEAN` syntax and constraints may differ by DBMS. The following repository uses identical fixed SQL templates for every request, without **implementing its own cache**. Reusing underlying prepared statements is handled by the configured driver/pool.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class AccountRepository {
    private static final String FIND_BY_ID = """
            SELECT account_id, display_name, email, active
            FROM customer_account
            WHERE account_id = ?
            """;

    private static final String SET_ACTIVE = """
            UPDATE customer_account
            SET active = ?
            WHERE account_id = ?
            """;

    public record AccountRow(
            long id, String name, String email, boolean active) {
    }

    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public Optional<AccountRow> findById(long id) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(FIND_BY_ID)) {

            statement.setLong(1, id);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                return Optional.of(new AccountRow(
                        rs.getLong("account_id"),
                        rs.getString("display_name"),
                        rs.getString("email"),
                        rs.getBoolean("active")));
            }
        }
    }

    public boolean setActive(long id, boolean active) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(SET_ACTIVE)) {

            statement.setBoolean(1, active);
            statement.setLong(2, id);

            int updated = statement.executeUpdate();
            if (updated > 1) {
                throw new SQLException("Expected at most one account row");
            }
            return updated == 1;
        }
    }
}
```

The code uses Java 17 or later (`record` and text blocks). Key points:

1. `DataSource` is a long-lived component usable concurrently by many requests.
2. Each method borrows **one `Connection`** and creates **one `PreparedStatement` for its operation**.
3. `id` and `active` values are bound via `setXxx`, never altering the SQL string.
4. `ResultSet` closes before statement; statement closes before connection via `try-with-resources`.
5. If the driver/pool has a cache, closing the statement **may** allow the cache to reclaim or keep prepared resources for reuse; if there is no cache, the API and correctness are unchanged.
6. No statement is returned outside the repository or shared with other threads.

`setActive` is a single DML statement; for operations involving multiple updates that must succeed together, a transaction via `setAutoCommit(false)`, `commit()`, and `rollback()` is still needed per business boundaries. Caching **does not** replace transactions or concurrency locking.

## 6. Reusing Statements in Batches and Within a Single Borrow

One way to reduce statement creation counts **without caching** is preparing a single SQL statement and executing multiple parameter sets on the same connection. For instance, updating status for multiple IDs:

```java
String sql = "UPDATE customer_account SET active = ? WHERE account_id = ?";

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            for (long id : accountIds) {
                statement.setBoolean(1, true);
                statement.setLong(2, id);
                statement.addBatch();
            }

            int[] counts = statement.executeBatch();
            // Apply business policy for checking counts here.
        }
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This snippet illustrates statement and transaction lifecycles; `accountIds` is a list of IDs provided by the caller. A real application must verify row counts and status codes `Statement.SUCCESS_NO_INFO`, `EXECUTE_FAILED`, as well as batch size limits and how the driver handles `BatchUpdateException`. `executeBatch()` only groups commands, without guaranteeing atomicity; the transaction on `Connection` defines the rollback boundary.

**The two reuse approaches have different roles:**

| Approach | Scope | Requires Cache Configuration? |
| --- | --- | --- |
| Reusing the same `PreparedStatement` in a loop/batch | While the statement remains open on one connection | No |
| Driver/pool reusing preparation work after statement closes | Across statement creations under compatible conditions | Yes, if caching is supported and enabled |

Do not try keeping `PreparedStatement` open across requests to achieve cache-like effects. Let the driver/pool manage cache lifecycles and keep business code concise, closing resources properly.

## 7. Calculating Resource Limits Across the Entire Pool

Suppose an application instance has:

- `P`: maximum physical connections in the pool.
- `C`: maximum prepared-statement cache entries **per physical connection**, if the driver/pool uses this cache model.
- `N`: number of application instances connecting to the database.

Potential cache entries at deployment scale can be estimated as:

\[
\text{Cached entries}_{\max} \approx P \times C \times N
\]

For example, an instance with `P = 20` and each connection holding up to `C = 50` entries has an aggregate capacity of **1,000 entries/instance**. Running **4 instances** can reach **4,000 entries**. This is a capacity budget, not a guarantee there will be exactly that many server statements: whether caching creates server handles, which entries get populated, and plan-sharing mechanisms depend on the driver/DB.

For real resources, also consider:

| Limit | Impact to Inspect |
| --- | --- |
| **Physical connection count** | Sockets, sessions, memory, DB connection limits |
| **Prepared statements per connection** | Server handles/cursors, metadata, native resources, cache entries |
| **Currently borrowed statements** | Cannot be reused while still executing or holding a result set |
| **Open result sets/cursors** | May hold server resources until closed/fully read |
| **Application memory** | SQL metadata, wrappers, parameter and result buffers |
| **Instance/pod count** | Multiplies total connection and cache demand by process count |
| **DBMS limits** | Max connections, max open cursors/prepared statements, per-session memory quotas |

If the DB restricts resources per session, **a larger cache is not necessarily better**. A pool of 40 connections with a 200-entry cache per connection can hold significantly more resources than a pool of 10 connections with a 30-entry cache, even though the workload may not need all those entries.

### Distinguish Cache Capacity From Concurrently Open Statements

A cache capped at `C = 50` entries does not necessarily stop a request from trying to open **100 active `PreparedStatement`s** on the same connection. Depending on the provider, the cache only stores returned entries, while currently borrowed statements and unclosed `ResultSet`s continue consuming resources. Therefore, bound both **usage patterns in code** and cache settings.

Similarly, bounding cache entries does not replace connection borrow wait timeouts. If all `Connection`s are busy, requests can still time out before ever touching the statement cache; to diagnose, inspect pool metrics and open transactions.

## 8. What Happens When the Cache Is Full?

Caches typically have an eviction policy for old or rarely used entries, such as a variant of **LRU** (*least recently used*). However, **JDBC does not standardize eviction algorithms for prepared-statement caches**. Drivers/pools may use limits by entry count, SQL length, memory, lifetime, or custom rules.

When a SQL template is no longer in the cache, the corresponding call may re-prepare the statement and incur extra cost. **Cache churn** happens when the number of frequently used SQL templates exceeds cache capacity: newly stored entries are evicted before their next reuse.

```text
Cache capacity = 3

Sequential load: SQL-A, SQL-B, SQL-C, SQL-D, SQL-A, SQL-B, ...

The cache may continuously evict older entries to accept new templates.
If the workload has more templates than capacity, hit ratio drops.
```

Do not fix churn by **growing the cache indefinitely**. First understand how many SQL templates are actually useful, each template's repetition frequency, statement sizes, and server resource costs. Fixing unstable SQL generation or keeping queries consistently parameterized often brings larger gains than raising cache entry counts.

### Statements Invalidated After DDL or Session Changes

Schema changes (`ALTER TABLE`, column type changes, dropping tables), permission updates, session changes, or connection errors can make old prepared handles or execution plans unusable. Some drivers/DBs automatically re-prepare; others may throw `SQLException` when the statement is next used.

Applications should not **catch every `SQLException` and retry writes indefinitely**: errors can stem from data, constraints, broken transactions, or indeterminate commit status. When deploying migrations, test cache invalidation behavior, connection replacement conditions, and safe retry policies on the target DB/driver.

## 9. Configuring Caching: Only Use Options Matching the Actual Component

Standard JDBC has `DataSource` and `Connection.prepareStatement()`, yet **there is no universal `maxPreparedStatementCacheSize` property across all pools and drivers**. Some drivers support client-side statement metadata caching or server handle caching; some pools provide their own caching features; many pools deliberately let the driver manage caching.

An appropriate configuration process:

1. **Identify the JDBC driver and version**, DBMS/version, and connection pool library.
2. **Identify which layer actually caches**; do not turn on two independent caches assuming they complement each other without knowing their interaction.
3. **Choose resource-based limits**: max entries per connection, max cacheable SQL size, lifetime, or eviction rules if available.
4. **Check server-side preparation**: some drivers have options controlling when statements are prepared server-side; this differs from client-side metadata caching.
5. **Measure with real workloads** and inspect DB metrics: memory, prepared handle counts, queries/second, latency, and resource errors.
6. **Test behavior after rollbacks, DDL, and connection switches** before rolling out to multi-instance environments.

Each driver has its own property names, and those names can change across versions. Therefore, this lesson does not assign a hypothetical set of config keys to all products. When using PostgreSQL JDBC, MySQL Connector/J, Oracle JDBC, or SQL Server JDBC, consult documentation for the **exact version**, especially sections on statement caching, server-side prepare, cursors, and statement closing.

### `Statement.setPoolable(...)` Is a Hint, Not Mandatory Caching

JDBC provides an API for a statement to indicate whether it is suitable for pooling:

```java
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setPoolable(true);
    // ... bind parameters, execute, read results ...
}
```

`setPoolable(true)` is a **hint** to the driver/pool depending on actual support; it does not mean caching is guaranteed on or that this entry will be retained. `statement.isPoolable()` returns the statement's hint status, **not a cache hit measurement**. For statements that should not be cached (such as extremely rare SQL or huge generated SQL strings), you can consider `setPoolable(false)` if the driver honors this hint; still test because not all implementations handle it identically.

Instead of hand-rolling a global `Map<String, PreparedStatement>` in the application, use the proven mechanism of your driver/pool. A custom map easily retains statements from closed connections, hands the same statement to multiple threads, fails to clean parameters, or fails to bound DB handles properly.

## 10. Statement State That Must Be Handled on Reuse

A `PreparedStatement` is a **stateful** object: parameter values, pending batch commands, current `ResultSet`, warnings, `queryTimeout`, `fetchSize`, `maxRows`, and various execution options can change during a statement's lifetime. When a driver/pool caches and reissues a statement, it needs a valid reset strategy; the JDBC API does not let applications assume every option starts at a specific value simply because `prepareStatement()` was just called.

Therefore, business code should protect itself:

- Bind **every placeholder** on each execution, including positions allowed to be `NULL`.
- Use `setNull(index, Types.X)` with the proper SQL type when passing SQL `NULL`.
- Explicitly set `queryTimeout`, `fetchSize`, or other options whenever a request's behavior **depends** on them; do not rely on state left behind by an earlier request.
- Call `clearBatch()` when discarding **unexecuted** batch commands; do not confuse it with `rollback()`.
- Close every `ResultSet` after reading and always close `PreparedStatement` when finished.
- Never pass a closed statement or one belonging to a connection returned to the pool to another thread.

Example with a nullable parameter:

```java
String sql = "UPDATE customer_account SET display_name = ? WHERE account_id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    if (newName == null) {
        statement.setNull(1, java.sql.Types.VARCHAR);
    } else {
        statement.setString(1, newName);
    }
    statement.setLong(2, accountId);
    statement.executeUpdate();
}
```

The snippet solely illustrates binding all parameters. With the `display_name NOT NULL` schema from earlier, `newName == null` will **be rejected by the DB**; that is right per the constraint. Real applications should validate inputs so they do not try passing `NULL` into required columns. The key takeaway is **never skip binding parameter 1** and accidentally reuse a value from another execution.

### What Role Does `clearParameters()` Play?

`PreparedStatement.clearParameters()` clears **currently bound parameter values**, useful in some loops reusing the same statement. It does not clear commands added to a batch (`clearBatch()` does that), does not replace closing the statement, and is not a cache-clearing command. When each turn binds all parameters, calling `clearParameters()` mechanically before every execution is unnecessary.

## 11. Monitoring Caches and Pools With Operational Metrics

There is no standard JDBC API returning **statement-cache hits**, **misses**, or **evictions** across all drivers. These numbers usually reside in metrics, JMX, logs, or monitoring tools specific to the driver/pool/DBMS.

| Metric Group | Questions to Answer |
| --- | --- |
| Pool: active / idle / total connections | Does the pool have enough connections? Are any connections held too long? |
| Pool: pending threads / acquisition latency | Are requests waiting to borrow connections? |
| Cache: hits, misses, evictions if available | Are SQL templates reusable, or is the cache churning? |
| DB: open prepared statements/cursors per session | Is caching pushing server-side resources near limits? |
| DB: parse/prepare rate and query execution time | Is preparation time actually a real bottleneck? |
| JVM: heap/native memory, GC | Is caching creating memory pressure? |
| Errors: timeouts/too many statements/invalid statements | Are there limit-exceeded errors or invalidations after migrations? |

**Cache hit ratio** is usually calculated from hits and misses actually emitted by a component:

\[
\text{Hit ratio} = \frac{\text{hits}}{\text{hits} + \text{misses}}
\]

This is a reference formula. If the driver does not publish hits/misses, **do not infer that ratio from query duration**. A fast query might be due to data in the DB's buffer cache, execution plan cache, or low network distance, not necessarily a prepared-statement cache hit.

Do not make a high hit ratio the sole goal. A cache with 99% hits that causes the DB to hold too many cursors can still be a bad configuration. Evaluate **latency, throughput, memory, fault tolerance, and DB limits** together.

### Distinguishing Connection Leaks From Legitimate Cache Resource Retention

A pool with 20 idle connections while the DB still shows many prepared handles **does not automatically prove a leak**: handles may be legitimately cached on idle sessions. Conversely, unclosed statements can leak even when cache size is set small.

To diagnose, trace `Connection`/`PreparedStatement` lifecycles in code, watch whether handle counts climb over time versus stabilizing after warm-up, and verify whether resources drop when physical connections actually close. When suspecting a leak, inspect `try-with-resources` and error paths first; do not just disable caching and treat the disappearing symptom as a fixed root cause.

## 12. Testing Effectiveness and Correctness When Caching Is Enabled

A useful benchmark compares **the same workload** with caching enabled versus disabled, with the same pool size, same SQL, same dataset, and same concurrent connections. Measure both the **warm-up** phase and steady state, since initial runs must prepare statements and populate the cache.

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Repeated fixed SQL | Call `findById` many times across different IDs | Correct results; if metrics exist, observe reuse rate |
| Cache disabled | Run the same workload with caching off | Unchanged functionality; measure baseline time and resources |
| Multiple physical connections | Increase concurrent requests within pool bounds | Inspect cache/handles per connection; do not assume one shared cache |
| Many rarely used SQL templates | Generate many distinct templates | Observe churn, evictions, or prepare overhead if metrics exist |
| Statements/result sets closed | Run sustained load and watch resources | No unbounded growth in handles or borrowed connections |
| Missing binding for one parameter | Write test checking setter branches | Code catches or binds all parameters; never reuses old values from prior requests |
| Batch fails mid-way | Throw error from an `executeBatch` inside a transaction | Rollback at right boundary, no out-of-contract partial results |
| Schema change in test environment | Run migration then re-run related SQL | Driver/DB handles invalidation or reports clear error; app does not swallow error |
| Physical connection replaced | Force pool to recreate connections in test | Old statements are not used across connections; new cache warms up if needed |
| Multi-instance system | Multiply application processes | Total connections/handles remain within DB budget |

### Verification via Controlled Experiments

A brief measurement procedure:

1. Pick **2–5 most frequently called SQL templates**, fixing dataset and query complexity.
2. Run with caching off and appropriate pool size to get a baseline.
3. Enable caching at one clearly identified layer, setting a **small, bounded** capacity.
4. Warm up the SQL templates across enough connections used by the real workload.
5. Compare p50/p95/p99 latency, throughput, parse/prepare rate, and DB resources.
6. Increase template count to observe churn, then raise/lower cache size if measurements justify it.
7. Test errors and migrations; only adopt the new config if both correctness and resource limits hold.

Avoid testing with only one thread and extrapolating performance when deploying dozens of instances. Cache hit rates, active connections, and DB pressure often shift under higher concurrency; in some workloads, keeping many physical connections spreads caches even thinner.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not closing `PreparedStatement` because caching is on | Holds active statements/cursors, can exhaust resources | Always use `try-with-resources` |
| Storing statements in a singleton shared across threads | Race conditions on parameters, results, and Connection lifecycle | Share `DataSource` only, never share mutable statements |
| Assuming pools always include a statement cache | Enabled in the wrong place or misjudging reuse | Check version-specific driver/pool docs |
| Enabling caching at multiple layers simultaneously without understanding interaction | Increases memory/handles, hard to diagnose benefit | Pick one caching strategy and measure in practice |
| Sizing cache only for a single connection | Total resources multiply by pool size and instance count | Budget `P × C × N` alongside DB limits |
| Increasing cache size indefinitely to improve hit ratio | Can exceed memory, max cursors, or session quotas | Set bounds, monitor evictions and resources |
| Building SQL by concatenating user input | SQL injection and huge number of SQL templates | Use `?` parameters and JDBC setters |
| Unlimited dynamic `ORDER BY`, comments, or whitespace | Cache key may change continuously | Keep SQL templates stable whenever possible |
| Believing `setPoolable(true)` guarantees cache hits | Misunderstands JDBC hint API | Inspect real driver/pool metrics |
| Forgetting to bind a parameter when statement is reused | Accidentally uses stale value or gets parameter error | Bind every placeholder each time |
| Using `clearParameters()` instead of `close()` | Fails to return statement/resources to proper lifecycle | `close()` promptly; clear only resets current parameters |
| Seeing DB hold prepared handles and concluding a leak | May be legitimate caching on idle connections | Observe cache cycle, close paths, and session lifetimes |
| Swallowing all `SQLException`s and auto-retrying `UPDATE` | May duplicate side effects, break transactions, or lose real errors | Classify errors, roll back, and retry whole transaction when safe |

## 14. Self-Check Exercises

**Exercise 1 — Resource budgeting.** A system runs 3 instances, each with a pool of at most 15 physical connections; the driver's cache holds at most 40 entries per connection. What is the theoretical total capacity of the per-connection caches?

**Answer:** `3 × 15 × 40 = 1,800` entries. This does not necessarily equal 1,800 server handles, since cache storage depends on the driver and DB.

**Exercise 2 — Should `close()` be omitted?** Since `PreparedStatement.close()` may return a statement to the cache, why must it still be called in `try-with-resources`?

**Answer:** Closing the statement is how the application ends ownership and lets the driver/pool release or reuse it properly. Skipping `close()` can leave the statement active and holding resources.

**Exercise 3 — One cache for the whole pool?** There are two physical `Connection`s A and B. A has cached `SELECT ... WHERE id = ?`; B has never run that SQL. Can we state a call on B is guaranteed to be a cache hit?

**Answer:** No. Prepared-statement caches are usually bound to physical connections; you can only conclude from the specific driver/pool mechanism and its metrics.

**Exercise 4 — Dynamic SQL.** A program builds `SELECT ... WHERE email = 'a@example.test'` and substitutes the email directly into the string on each request. Point out two issues regarding security and caching.

**Answer:** Data is unparameterized, creating SQL injection risk; different emails produce different SQL templates, lowering cache reusability. Fix to `WHERE email = ?` and `setString(1, email)`.

**Exercise 5 — `setPoolable`.** A statement returns `isPoolable() == true`. Can we conclude the statement is currently in the cache and the next run will be faster?

**Answer:** No. This is a pooling hint status, not hit/miss statistics or a guarantee about execution plans.

**Exercise 6 — Diagnosing resources.** A pool has many idle connections, the DB still holds many prepared handles, and the handle count stays steady after warm-up. Is this definitely a leak? What additional metrics should you inspect?

**Hint:** Not necessarily. Inspect per-session resources, open statement counts, cache entries, close lifecycles, pool active/idle, and behavior when physical connections actually close.

**Exercise 7 — Transactions and caching.** In a money-transfer transaction, the debit command succeeds while the credit command fails. Does a prepared-statement cache make the two changes atomic?

**Answer:** No. You need the same `Connection`, `autoCommit = false`, `commit()` if both succeed, or `rollback()` on failure. Caching only affects statement preparation overhead.

**Exercise 8 — Choosing configuration.** Two workloads both have 10,000 requests/minute: workload A repeats 5 SQL templates, workload B generates 8,000 rarely used SQL templates. Which workload is more likely to benefit from a small-capacity cache?

**Answer:** Workload A generally has a higher hit opportunity. For B, a small cache easily churns; review SQL generation or pick an appropriate query strategy before increasing cache size.

## Summary

In JDBC, a `PreparedStatement` cache is a **driver/pool/DB-dependent optimization**, not a mandatory part of `Connection.prepareStatement()`. Its main value is reusing preparation work for **stable SQL templates**, though each physical connection may hold its own resources and the total budget scales with **pool size × cache size × instance count**. Whether caching is on or off, application code must bind all parameters, use `try-with-resources` to close `ResultSet`/statements/connections, never share statements across threads, and manage transactions using standard JDBC APIs. Choose bounded resource limits, measure hits/misses and server costs where metrics are available, test invalidation and failure cases, and optimize SQL templates before expanding caches.
