# Reading SQL With Parameters to Reproduce Queries Accurately

A SQL query containing `?` placeholders is not enough to reproduce a MyBatis query. You need to know which values are bound in what order, which Java/JDBC types are used, whether a TypeHandler performs any conversion, and which database context the query runs in. The same SQL with different parameter values, parameter types, schema, or data can produce very different results and execution times.

Reading logs properly answers two distinct questions: which query the application actually sent, and how the database executed that query. If you simply copy SQL and replace placeholders with literals that look like log output, you may end up measuring a different query from the one the application ran.

This lesson explains how to collect MyBatis SQL and parameters, replay them using a prepared statement, and use the reproduced query for performance analysis.

## 1. Components That Make Up a Single Execution

A useful reproduction record includes:

```text
Mapped statement id
+ final SQL sent to JDBC
+ positional parameter list
+ parameter types and conversion rules
+ database/schema/session context
+ data and observation timestamp
+ execution mode and measurement method
```

| Component | Example | Why It Is Needed |
| --- | --- | --- |
| Statement id | `com.example.order.OrderMapper.findPage` | Locate the exact Mapper and SQL version |
| Post-dynamic SQL | `... status = ? ... customer_id IN (?, ?)` | Know active dynamic branches and actual placeholder count |
| Bind order | Position 1 is tenant, position 2 is status | Avoid confusing method argument order with SQL parameter order |
| Java/JDBC type | `Long/BIGINT`, `String/VARCHAR` | Affects conversion and how the database processes values |
| TypeHandler | Default or custom handler | Java value may differ from the bound value |
| Session context | Schema, timezone, isolation, role | Affects semantics and data visibility |
| Representative data | Large tenant, time range, selectivity | Plans and timings depend on data distribution |
| Measurement | Database time vs. full Mapper call | Avoid comparing two different quantities |

You do not need to log the entire request object just to know the query. You need the exact data involved in building the SQL, binding parameters, and establishing the execution context.

## 2. Dynamic SQL Example and Bind Order

Suppose a Mapper takes a filter and a row limit:

```java
List<OrderRow> findPage(
    @Param("filter") OrderFilter filter,
    @Param("limit") int limit
);
```

`OrderFilter` provides `tenantId`, `status`, `createdFrom`, and `customerIds` properties. The example query uses PostgreSQL pagination syntax and the `timestamp without time zone` type corresponding to `LocalDateTime`:

```xml
<select id="findPage" resultType="com.example.order.OrderRow">
  SELECT id, status, created_at
  FROM orders
  WHERE tenant_id = #{filter.tenantId,jdbcType=BIGINT}

  <if test="filter.status != null">
    AND status = #{filter.status,jdbcType=VARCHAR}
  </if>

  <if test="filter.createdFrom != null">
    AND created_at &gt;=
        #{filter.createdFrom,jdbcType=TIMESTAMP}
  </if>

  <if test="filter.customerIds != null">
    <choose>
      <when test="filter.customerIds.size() > 0">
        AND customer_id IN
        <foreach collection="filter.customerIds"
                 item="customerId"
                 open="(" separator="," close=")">
          #{customerId,jdbcType=BIGINT}
        </foreach>
      </when>
      <otherwise>
        AND 1 = 0
      </otherwise>
    </choose>
  </if>

  ORDER BY created_at DESC, id DESC
  LIMIT #{limit,jdbcType=INTEGER}
</select>
```

In this example, `customerIds=null` means do not filter by customer; an empty list means no customers match. This contract is written explicitly so an empty list does not accidentally turn into an unfiltered broad query.

With inputs:

```text
tenantId    = 42L
status      = "PAID"
createdFrom = LocalDateTime: 2026-11-01T00:00
customerIds = [120L, 121L]
limit       = 50
```

The equivalent SQL after dynamic processing is:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
  AND customer_id IN (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?
```

Bind table:

| JDBC Position | Meaning | Value | Java Type | Declared JDBC Type |
| --- | --- | --- | --- | --- |
| 1 | Tenant | `42` | `Long` | `BIGINT` |
| 2 | Status | `PAID` | `String` | `VARCHAR` |
| 3 | Timestamp | `2026-11-01T00:00` | `LocalDateTime` | `TIMESTAMP` |
| 4 | First customer | `120` | `Long` | `BIGINT` |
| 5 | Second customer | `121` | `Long` | `BIGINT` |
| 6 | Limit | `50` | `Integer` | `INTEGER` |

There are only two Java arguments on the Mapper method, yet there are six JDBC positions. Bind order follows the parameter mappings in the post-dynamic SQL, not the method's argument list.

If `status=null`, the status condition is omitted from the SQL and the positions of subsequent parameters shift. You cannot take the SQL from one invocation and pair it with the parameter list from another.

## 3. Targeted MyBatis Logging

In a Spring Boot application using the corresponding logging system, you can enable `DEBUG` level for a single statement:

```yaml
logging:
  level:
    com.example.order.OrderMapper.findPage: DEBUG
```

Logger names are usually tied to the statement ID; if the project configures a log prefix or a custom logging mechanism, adjust accordingly. Enabling logging for the exact statement or namespace avoids generating excessive log volume while analyzing one query.

An illustrative log snippet:

```text
Preparing: SELECT id, status, created_at FROM orders
           WHERE tenant_id = ? AND status = ?
           AND created_at >= ? AND customer_id IN (?, ?)
           ORDER BY created_at DESC, id DESC LIMIT ?

Parameters: 42(Long), PAID(String),
            2026-11-01T00:00(LocalDateTime),
            120(Long), 121(Long), 50(Integer)

Total: 50
```

The exact format depends on version and logging implementation. Read the parts as follows:

- `Preparing` is the SQL prepared for execution, usually still containing placeholders.
- `Parameters` describes the bound values observed along MyBatis's JDBC path.
- `Total` usually reflects the number of result rows read through the logging mechanism, not execution time and not how many rows the database scanned.

Parameter logs are a human-readable representation, not a data format that can always be parsed back accurately. A string containing commas, parentheses, or newlines can immediately break comma splitting. Binaries, JSON, arrays, and driver objects may also not be fully represented.

The `TRACE` level may additionally log result contents. You do not need to enable it just to capture SQL and parameters, especially when results are large or contain sensitive data.

### Correlating Lines From the Same Call

When multiple requests run concurrently, SQL logs and parameter logs can interleave. Use request ID, trace ID, thread, and timestamp to correlate a single execution accurately. Thread name alone is insufficient in environments that reuse threads or execute asynchronously.

If a request runs multiple queries, you also need the statement ID and event ordering. Do not pair `Preparing` from a child query with `Parameters` from a parent query merely because they sit next to each other in a log file.

## 4. Parameters Before and After a TypeHandler Can Differ

Consider a Java enum:

```java
OrderStatus.PAID
```

The value received by JDBC might be:

```text
"PAID"   if storing the enum name
2        if using a numeric code convention
"P"      if a custom TypeHandler converts it to a domain code
```

Replaying with the string `PAID` is wrong if the real handler binds `P`. Similarly:

| Java Input | Possible Conversion |
| --- | --- |
| Value type `OrderCode` | Handler extracts internal string |
| `Instant` or `OffsetDateTime` | Time representation converted by handler and driver |
| JSON object | Serialized to a string or a driver-supported type |
| Enum | Name, ordinal, or custom code |
| Encrypted value | Handler produces a storage representation different from raw data |

Therefore, distinguish between:

```text
Value in request
       != always
Java value in parameter object
       != always
Value and type sent over JDBC
```

Logging at `Executor` or on the parameter object is useful for knowing business inputs. Observing JDBC bind calls is useful for knowing what was actually passed to the database. Do not treat those two observation points as equivalent in every application.

For null parameters, preserve both position and type information. `NULL` is not the same as the string `"null"`, `0`, or an empty string. Some drivers require appropriate JDBC type metadata when setting null; copying only the word `null` from a log loses this detail.

## 5. What Does `BoundSql` Help You Observe?

`MappedStatement` represents a MyBatis statement; `BoundSql` contains the SQL generated from the inputs along with the parameter mapping list for that generation pass.

An illustrative metadata inspection snippet:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;

Map<String, Object> parameters = new HashMap<>();
parameters.put("filter", filter);
parameters.put("limit", limit);

MappedStatement statement = factory.getConfiguration()
    .getMappedStatement(
        "com.example.order.OrderMapper.findPage"
    );

BoundSql boundSql = statement.getBoundSql(parameters);
List<ParameterMapping> mappings = boundSql.getParameterMappings();

System.out.println(boundSql.getSql());
for (int i = 0; i < mappings.size(); i++) {
    ParameterMapping mapping = mappings.get(i);
    String handlerName = mapping.getTypeHandler() == null
        ? "<none>"
        : mapping.getTypeHandler().getClass().getName();

    System.out.printf(
        "position=%d property=%s javaType=%s jdbcType=%s mode=%s handler=%s%n",
        i + 1,
        mapping.getProperty(),
        mapping.getJavaType(),
        mapping.getJdbcType(),
        mapping.getMode(),
        handlerName
    );
}
```

`factory`, `filter`, and `limit` are objects available in the inspection context. The map in the example holds the exact `@Param` names used by the XML. A manually constructed parameter object whose structure differs from runtime may generate different SQL or fail expression evaluation.

This snippet does not execute the query and does not print data values. In a real application, use the project's diagnostic mechanism or logger instead of `System.out`.

### Do Not Fetch Every Value Solely via Getters on the Parameter Object

`<foreach>` and `<bind>` can create additional parameter values or names. MyBatis maintains additional parameters inside `BoundSql` to support these cases.

The property name in a parameter mapping for a loop item may be an internal generated name rather than the string `filter.customerIds[0]`. Internal names can vary by processing path and version; do not write a collector that relies on a guessed prefix.

If writing a diagnostic tool, account for `BoundSql.hasAdditionalParameter(...)` and `getAdditionalParameter(...)`, the parameter object's type, and `ParameterHandler` rules. You cannot rely solely on:

```java
parameterObject.toString()
```

to infer the positional bind list.

You also should not reimplement the entire binding logic just to build a complete SQL line. In systems with handlers, providers, null parameters, and plugins, observing at the proper layer is usually more reliable than a custom string-replacement utility.

### Manually Created `BoundSql` May Not Be the Final SQL

Pagination, multi-tenancy interceptors, or other plugins may modify the SQL or parameter mappings along the execution path. Calling `MappedStatement.getBoundSql(...)` separately outside that path only shows the SQL at BoundSql creation time and does not guarantee it reflects subsequent changes.

When you need to prove what SQL is sent to the database, observe the prepared statement and actual bind calls. If using an interceptor to collect data, understand plugin ordering and interception points; verify using a query with known results rather than assuming any single interception point suffices.

For callable statements, `OUT` and `INOUT` parameters must be recorded with their mode and position. They cannot be treated like an input-only parameter list of a standard `SELECT`.

## 6. Why Not Replace Each `?` With a String From the Log?

A readable example:

```sql
WHERE customer_name = 'O''Brien'
```

The original string is `O'Brien`; SQL literals must be escaped according to the syntax of the database engine in use. Other types also have specific representations:

- Timestamps with or without timezone.
- Binary and UUID.
- Booleans, enums, JSON, ARRAYs.
- Decimal values with precision/scale.
- SQL `NULL` with or without an explicit type cast.

A `?` inside a string literal or comment is also not necessarily a placeholder. Running a regex replacement over the entire SQL is unaware of syntactic structure and can substitute the wrong positions.

Even if you produce semantically valid literal SQL, the database may choose a different execution plan between a literal query and a prepared statement with specific parameter types. That matters especially when investigating a query that is only slow for certain values.

You can generate a readable SQL version for discussion, but you must keep the prepared SQL and bind table as the source of truth for reproduction. If the readable version masks or truncates parameters, state clearly that it is no longer sufficient for exact replay.

## 7. Reproducing via a JDBC Prepared Statement

For the initial example, the closest approach to the application is replaying the SQL with placeholders and setting parameters via JDBC:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

static List<Long> replay(Connection connection) throws SQLException {
    String sql =
        "SELECT id, status, created_at " +
        "FROM orders " +
        "WHERE tenant_id = ? " +
        "AND status = ? " +
        "AND created_at >= ? " +
        "AND customer_id IN (?, ?) " +
        "ORDER BY created_at DESC, id DESC " +
        "LIMIT ?";

    List<Long> ids = new ArrayList<>();
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, 42L);
        statement.setString(2, "PAID");
        statement.setObject(
            3,
            LocalDateTime.of(2026, 11, 1, 0, 0)
        );
        statement.setLong(4, 120L);
        statement.setLong(5, 121L);
        statement.setInt(6, 50);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                ids.add(resultSet.getLong("id"));
            }
        }
    }
    return ids;
}
```

The example uses a driver supporting JDBC 4.2 for `LocalDateTime`, matching the corresponding handler path in a typical MyBatis setup. If your project's handler sets parameters differently, reproduce that exact mechanism.

The passed-in connection must have the proper context: database, schema, session settings, and required transaction state. The method does not alter auto-commit or commit/rollback because those decisions belong to the connection owner.

The method reads through all results to avoid measuring only the query submission step. It only retrieves `id`, so it does not yet reproduce the cost of instantiating full `OrderRow` objects or MyBatis nested queries. If you need to measure the full Mapper call, test via the Mapper itself with its real `resultMap`, plugins, and configuration.

### Null Inputs

If a placeholder actually receives null, set null with the appropriate type, for example:

```java
statement.setNull(position, java.sql.Types.VARCHAR);
```

However, if dynamic SQL omitted the condition altogether when the input was null, that placeholder no longer exists to bind. You must reproduce the generated SQL, not just the original request inputs.

## 8. Reproducing With Database Tools

If the tool supports typed binds, prefer keeping placeholders and declaring parameter types. With PostgreSQL, you can illustrate this using a server-side prepared statement:

```sql
PREPARE order_lookup(
    bigint,
    varchar,
    timestamp,
    bigint,
    bigint,
    integer
) AS
SELECT id, status, created_at
FROM orders
WHERE tenant_id = $1
  AND status = $2
  AND created_at >= $3
  AND customer_id IN ($4, $5)
ORDER BY created_at DESC, id DESC
LIMIT $6;

EXECUTE order_lookup(
    42,
    'PAID',
    TIMESTAMP '2026-11-01 00:00:00',
    120,
    121,
    50
);

DEALLOCATE order_lookup;
```

This is PostgreSQL syntax, not generic SQL for all databases. The `timestamp` type in the example fits the assumption of `LocalDateTime` and a timezone-naive column. If the application uses data with an offset or timezone, substitute types and values per the actual contract.

Server-side prepared statements in a database tool are a useful cross-check, but they do not automatically reproduce every driver setting, prepare strategy, or statement usage history of the application.

When inspecting an execution plan with runtime metrics, PostgreSQL can use:

```sql
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE order_lookup(
    42,
    'PAID',
    TIMESTAMP '2026-11-01 00:00:00',
    120,
    121,
    50
);
```

Run this before `DEALLOCATE`. `ANALYZE` executes the query to gather metrics; for statements that mutate data, do not run it just to inspect a plan without an appropriate test environment and transaction boundary.

When comparing plans, preserve bind types and pay attention to prepared statement plan selection behavior. A single run with literals in a tool does not prove the application will use the same plan after repeated executions.

## 9. Preserve Context So Results Are Meaningful

### 9.1. Database, Schema, and Access Privileges

The same table name `orders` can refer to different tables if the schema or search path differs. Roles, row-level security, and tenant configurations can also change the visible dataset.

Verify the connection target and session context rather than comparing only the database host. Avoid putting credentials or URLs containing secrets into diagnostic records.

### 9.2. Time and Precision

Preserve:

- Java type: `LocalDateTime`, `Instant`, `OffsetDateTime`, or another type.
- SQL type of both column and parameter.
- Timezone/offset values if the data carries this information.
- Fractional second precision and related rounding rules.

A timestamp displayed identically on two screens is not guaranteed to be the same instant. Changing a literal from timezone-aware to timezone-naive can alter both the result set and the selectivity of a time predicate.

### 9.3. Data and Parameter Distribution

A tenant with millions of orders differs from a tenant with a few hundred. Two statuses can have vastly different frequencies. An `IN` list with 2 elements differs from one with 2,000 elements in generated SQL, bind count, and processing cost.

If sensitive data must be replaced with test data, preserve characteristics that affect the query such as cardinality, match rate, and time-range width. Replacing every value with a random ID that has no data often makes queries artificially fast.

### 9.4. Transactions, Snapshots, and Replicas

A query inside a long transaction may read a different snapshot than a newly opened query in a client. A read replica also has different data or load than the primary.

To reproduce a result discrepancy, compare isolation levels and data timing. To analyze performance, record both the read target and relevant load conditions; do not attribute differences between primary and replica to MyBatis without measuring them separately.

## 10. Measure the Same Scope

The duration of a Mapper call can include:

```text
Waiting for connection
+ preparing statement
+ binding parameters
+ database execution
+ transferring and reading rows
+ TypeHandler
+ object creation / resultMap
+ additional queries if any
```

A database tool showing only server execution time does not measure all of those parts. Conversely, API request duration may include many steps outside the query.

| Scope | Used to Identify |
| --- | --- |
| Plan and database-side time | Scans, joins, sorts, locks, row estimates |
| JDBC time including full result read | Driver, network, and fetch impact |
| Mapper time | Mapping, TypeHandlers, nested queries, and plugins |
| Business/request time | Pool, multiple queries, and application processing |

`fetchSize` is not `LIMIT`; it is usually a hint about how the driver retrieves batches of rows and behaves depending on the environment. Reading the first 50 rows and stopping also differs from reading an entire large result set.

If the Mapper gets data from cache, there may be no JDBC query during the measured call. Distinguish cache hits from actual queries and keep comparison conditions consistent. Do not disable all caches in production just to take a simple measurement.

If the database runs fast but the Mapper is slow, check actual query count, nested selects, number of objects created, TypeHandlers, and connection acquisition time. Optimizing indexes will not fix time spent primarily outside the database.

## 11. Record Safely While Retaining Enough to Reproduce

SQL and parameters can contain personal data, tokens, or business content. Collect them selectively by statement and time window, controlling storage location and retention according to project rules.

A structured record should keep separately:

```text
statementId
sqlWithPlaceholders
binds[position, javaType, jdbcType, handler, valueOrReference]
context[database, schema, timezone, isolation, driver]
measurement[scope, duration, rows]
```

If values are masked, you can keep a reference to a test dataset or an authorized store rather than printing raw values into general logs. Do not claim a masked log is sufficient for exact reproduction if decisive values were actually lost.

Do not use literal SQL stitched from log data to rebuild queries inside the application. The goal here is diagnostics; the application execution path must still bind parameters via prepared statements and apply whitelist rules for structural parts that cannot be bound, such as sort column names.

## 12. Workflow for Reproducing a Slow Query

1. Pick a statement ID and a specific invocation with clear correlation tracing.
2. Capture the SQL after dynamic processing and relevant plugin modifications.
3. Build a positional parameter table, including nulls, Java/JDBC types, and TypeHandlers.
4. Confirm the SQL and parameter set came from the same execution.
5. Replay using a prepared statement against representative database context and data.
6. Verify results first, including expected ordering and row count.
7. Measure the same scope; read all results if comparing total query completion time.
8. Inspect the execution plan and database metrics if the slowness is server-side.
9. If the slowness is outside the server, check fetching, mapping, additional queries, and the pool.
10. After making changes, re-run the same set of scenarios rather than picking only one favorable input.

A reliable reproduction does more than make the SQL runnable in a database tool. It preserves the factors that determine behavior: actual SQL structure, bind positions and types, representative data, session context, and the exact measurement scope being explained.