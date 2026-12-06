# Role of fetchSize and JDBC Driver Dependencies

`fetchSize` is a hint to the JDBC driver specifying how many rows to retrieve when more data is needed from a `ResultSet`. In MyBatis, this value can be set at the configuration or statement level to tune how large result sets are read.

Crucially, `fetchSize` does not limit the total number of rows returned by a query and does not automatically turn a `List` result into a low-memory stream. Actual effectiveness depends on the JDBC driver, connection mode, `ResultSet` type, and how Java code consumes the data.

## 1. Which layer does fetchSize affect?

A read pipeline has multiple layers that hold or process data:

```text
Database produces results
    |
    +-- JDBC driver receives and buffers data
            |
            +-- MyBatis reads ResultSet and maps each row
                    |
                    +-- Application holds List or processes incrementally
```

`fetchSize` primarily relates to how the driver fetches additional rows. It does not directly control every memory region across all four layers.

For example, suppose a query returns 500,000 rows with `fetchSize=500`:

- Total results can still be 500,000 rows.
- The driver may use the 500 hint to coordinate batched fetching if the current mode supports it.
- If the Mapper returns `List<OrderRow>`, MyBatis still has to build a list holding all 500,000 objects before the method returns.

Therefore, "setting a small fetch size" and "not holding all results in the heap" are two separate requirements to solve independently.

## 2. Distinguishing from LIMIT, page size, and Cursor

| Tool | Primary purpose | Automatically limits total SQL rows? |
|---|---|---|
| `LIMIT`, `FETCH NEXT`, or equivalent syntax | Limits the set of rows the query returns | Yes, per written syntax |
| API page size | Contract for returning data to the caller | Only when implemented as an appropriate limit |
| JDBC `fetchSize` | Hint for how ResultSet fetches additional rows | No |
| MyBatis `Cursor` | Lets the application traverse results incrementally | Does not automatically add SQL limits |
| MyBatis `ResultHandler` | Processes results via callback | Does not automatically add SQL limits |

To read a large query with controlled application memory, incremental consumption generally needs to be paired with a driver mode that genuinely avoids buffering the entire result set.

Conversely, a 20-row SQL page may not need a large fetch size. Optimization depends on the actual data volume read, not the setting's name alone.

## 3. Configuring in MyBatis

### 3.1. Per XML statement

```xml
<select id="scanOrders"
        resultType="example.order.OrderRow"
        fetchSize="500"
        resultSetType="FORWARD_ONLY"
        useCache="false">
    SELECT id, order_code, created_at
    FROM purchase_order
    WHERE created_at &gt;= #{from}
      AND created_at &lt; #{to}
    ORDER BY id
</select>
```

Statement `fetchSize` is used to configure the underlying JDBC statement. `FORWARD_ONLY` expresses forward-reading intent; it suits many scan flows while still requiring driver-condition checks.

`useCache="false"` avoids second-level caching for the statement per the example's policy; it is not a switch to enable driver streaming.

### 3.2. MyBatis default value

```xml
<settings>
    <setting name="defaultFetchSize" value="500"/>
</settings>
```

With the corresponding configuration mechanism in MyBatis Spring Boot starter:

```yaml
mybatis:
  configuration:
    default-fetch-size: 500
```

Statements can override the default with their own value. Setting one large value for every query is not necessarily ideal, especially when an application mixes small single-order lookups, LOB queries, and data export jobs.

If fetch size is unset, the driver uses its own default behavior. Do not assume defaults equal the same row count across all drivers.

### 3.3. Mapper annotations

```java
@Options(fetchSize = 500, resultSetType = ResultSetType.FORWARD_ONLY)
@Select("SELECT id, order_code FROM purchase_order ORDER BY id")
List<OrderRow> findAll();
```

`@Options` and `@Select` belong to MyBatis; `ResultSetType` belongs to `org.apache.ibatis.mapping`. The example validly configures fetch size via annotations, yet the `List` return type still means the application asks to accumulate all results.

## 4. Zero, positive values, and driver-specific conventions

In standard JDBC usage, a positive number hints the fetch batch size; zero lets the driver pick its default behavior.

Do not infer that a positive number is strictly honored row-for-row, round-trip-for-round-trip, or per TCP packet. Drivers can employ internal buffers, prefetching, or specific constraints.

Some drivers have special conventions outside general usage. For instance, MySQL Connector/J has a streaming mode triggered by the special value `Integer.MIN_VALUE` under matching statement conditions.

That is a driver-specific convention, not a negative fetch size you can drop into shared configurations for PostgreSQL, Oracle, or SQL Server. Unsupported values may be rejected or behave unexpectedly.

## 5. PostgreSQL: requires combining transaction and ResultSet type

With the PostgreSQL JDBC driver, batched cursor reading typically requires conditions such as:

- The connection is not running in auto-commit mode for that query.
- Fetch size is a positive number.
- The ResultSet suits forward reading, typically `TYPE_FORWARD_ONLY`.
- The statement and execution mode satisfy the driver's cursor requirements.

Merely setting `fetchSize=500` while running under an incompatible auto-commit execution path should not be expected to make the driver hold a transactional cursor and fetch in batches as intended.

In MyBatis-Spring, a properly configured `@Transactional` method can supply the needed transaction boundary. Reading the cursor must take place while the transaction and connection remain open.

```text
Start transaction
    --> open query/cursor
    --> fetch and process results incrementally
    --> close cursor
    --> complete transaction
```

`readOnly=true` expresses the intent of a read task, but does not substitute for an active transaction. The method still must be invoked through the proper Spring proxy using the right transaction manager and data source.

## 6. MySQL Connector/J: distinguish cursor fetching and streaming

Connector/J offers distinct result-reading modes. Setting a positive fetch size alone is insufficient to infer that the default mode switched from full buffering to batched fetching.

### 6.1. Cursor fetching with a positive size

An illustrative configuration for Connector/J's cursor path might include:

```yaml
spring:
  datasource:
    url: jdbc:mysql://localhost:3306/app?useServerPrepStmts=true&useCursorFetch=true
```

Combined with a statement having a positive fetch size and matching result set type, the driver can use cursor fetching. These properties must be verified against the exact Connector/J version and how the application creates statements.

Do not treat this URL as a universal setting for every driver named MySQL or for the MariaDB driver. Different libraries can have different properties and mechanics.

### 6.2. Streaming via a special value

Connector/J also provides a streaming mode tied to forward-only/read-only statements and the special fetch size `Integer.MIN_VALUE`. This is a separate contract requiring the driver's specific conditions to be satisfied.

In that streaming mode, running another query on the same connection before the prior result is consumed or closed can be restricted. This directly affects nested selects, lazy loading, or callback code calling other Mappers while iterating results.

Do not switch to that special value in a global default configuration just to handle one large export task. Choose statement-level settings and appropriate consumption paths, then verify connection lifecycle.

## 7. Oracle and SQL Server: examine driver buffering too

With Oracle JDBC, fetch size relates to row prefetching and fetch round trips. Consider row size, large data types, and how the driver applies the setting; do not blindly set one huge number as a default for every query.

With the Microsoft JDBC Driver for SQL Server, response buffering modes, ResultSet types, and cursor usage can strongly affect data retention. A single fetch size value does not capture the driver's entire buffering policy.

The common principle is verifying on the specific driver. Two applications both setting `fetchSize=500` on different database systems or statement modes can exhibit vastly different memory usage, network round trips, and resource hold times.

## 8. Using Cursor inside an open transaction scope

The Mapper can return a `Cursor` for incremental consumption:

```java
package example.order;

import java.time.LocalDateTime;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface OrderMapper {
    Cursor<OrderRow> scanOrders(@Param("from") LocalDateTime from,
                                @Param("to") LocalDateTime to);
}
```

This method corresponds to the `scanOrders` statement in the XML example. The `OrderRow` model has matching mapped properties.

The service manages the entire lifecycle inside a transactional method:

```java
@Service
public class OrderScanner {
    private final OrderMapper orderMapper;

    public OrderScanner(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(readOnly = true)
    public void scan(LocalDateTime from,
                     LocalDateTime to,
                     Consumer<OrderRow> sink) throws IOException {
        try (Cursor<OrderRow> cursor = orderMapper.scanOrders(from, to)) {
            for (OrderRow row : cursor) {
                sink.accept(row);
            }
        }
    }
}
```

`Consumer` belongs to `java.util.function`; `IOException` belongs to `java.io` because closing the cursor may require handling resource-close errors. Service and transaction annotations belong to Spring. The example assumes the call passes through a transaction proxy and the manager uses the same data source as the Mapper.

The crucial point is that the cursor is traversed and closed before the method returns. Do not return the cursor to the caller and let the transaction close before iteration even begins.

The `sink` must also process incrementally. If the callback merely appends every `OrderRow` to a large list, the application still retains all data and negates memory savings at the consumption layer.

## 9. MyBatis Cursor alone does not guarantee the driver skips full buffering

`Cursor` prevents MyBatis from immediately assembling a full `List` for the caller. Yet if the driver has already pulled the entire result set into its own buffer, a large chunk of memory may already be occupied before the Java loop processes rows incrementally.

Therefore, verify both sides:

```text
Does MyBatis consume incrementally?
    +-- Yes: appropriate Cursor or ResultHandler

Does the driver fetch/buffer incrementally?
    +-- Requires fetchSize and specific driver conditions to be met
```

Nested result mapping can also require holding state to assemble object graphs. If the task only needs flat data export, a lean result model with just the needed columns is much easier to control than a complex association/collection graph.

Do not use `fetchSize` to mask queries selecting too many columns or loading unnecessary large LOBs. A single very large row can still pressure memory even with a fetch size of 1.

## 10. Balancing network round trips and memory

Smaller fetch sizes can reduce data held per batch while increasing fetch round trips. Larger fetch sizes can reduce round trips while increasing buffered data and memory usage.

A rough estimate:

```text
data per batch ≈ rows per batch × data size per row
```

If one row is roughly 2 KiB, 500 rows correspond to around 1 MiB of raw data. This excludes driver buffers, JDBC structures, Java objects, strings, collections, and mapping overhead.

Do not treat that formula as a guaranteed heap bound. It only helps compare scale when selecting candidate values to benchmark.

Test candidates such as 100, 500, and 2,000 can give baseline comparison data, though no single number is optimal for every query or network link.

## 11. Connection hold time is also a cost

An incremental read stream can hold the connection, statement, and transaction open throughout consumption. If the downstream receiver is slow, database resources can stay occupied for a long time even though application heap dropped.

For instance, streaming directly to a slow consumer can keep a pooled connection in use far longer than the raw database read time.

Measure all of the following:

- Time from opening the query to the first row.
- Total read and processing time.
- Active connections and pool wait times.
- Driver memory alongside application heap.
- Impact of long read transactions on the database.

For very long tasks, partitioning ranges via keyset pagination or processing batches with clear resource boundaries may fit better than one very long-lived cursor. That choice must consider snapshot requirements and task retryability.

## 12. Verifying with real drivers and representative data

A useful test checks more than whether the statement has the right fetch size value. Run against the real driver with sufficient rows and representative row sizes:

| Scenario | Observation goal |
|---|---|
| Mapper returning List, varying fetchSize | See that driver tuning does not eliminate the full list in application memory |
| Cursor with unmet driver conditions | Detect whether the driver still buffers large amounts of data |
| Cursor with met driver conditions | Measure memory and incremental fetch timing |
| Stopping mid-stream | Confirm cursor and resources close properly |
| Callback throwing an error | Confirm connection/transaction are not unexpectedly held |
| Results with large rows or nested mapping | Evaluate costs beyond simple row counts |

Inspect runtime configuration: which driver is loaded, which version, whether the URL has required properties, whether transactions are genuinely active, and what mode the ResultSet is created in.

Do not mock the Mapper to conclude that `fetchSize` lowers driver memory. Mocks only test Java logic above JDBC and bypass the actual data-fetching mechanics.

## 13. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| `fetchSize=500` makes the query return only 500 rows | Total rows are still determined by SQL |
| Using Cursor means memory is always small | The driver or consumer layer can still retain large data |
| One setting works identically across all drivers | Cursor, streaming, and buffering conditions are driver-dependent |
| `useCache=false` turns on streaming | Second-level caching and JDBC fetch modes are separate concerns |
| Larger values are always faster | There is a tradeoff among fetch trips, memory, and driver handling |
| Having `@Transactional` in code is enough | An active transaction must actually run via proxy on the right resources |
| Iterating a cursor after the service returns is safe | Session/transaction may already have closed before data is read |

## 14. Practical selection approach

First determine the total data to read in SQL and how the application will consume results. If incremental reading is needed, keep Cursor/ResultHandler lifecycles within valid resource boundaries and verify JDBC driver conditions.

Then select `fetchSize` through measurement while monitoring memory, fetch trips, and connection hold durations. An effective configuration coordinates SQL, MyBatis, the driver, and result-handling code rather than simply putting a number in XML.