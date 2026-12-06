# Using Cursor to Traverse Results and Closing Resources Promptly

MyBatis's `Cursor<T>` allows traversing results via an iterator without building a `List<T>` containing the entire result set upfront. It fits large read tasks such as data exports or sequential processing, while holding JDBC resources open for the duration of traversal.

The critical concern is not merely changing the mapper's return type. The cursor must be consumed while the `SqlSession`, connection, and transaction remain valid; afterward it must be closed whether traversal finishes, stops early, or encounters an error. Batch fetching behavior also depends on the JDBC driver and fetch configuration.

## 1. How does Cursor differ from List?

| Characteristic | List<T> | Cursor<T> |
|---|---|---|
| When the full list is built | Usually before the mapper returns | Mapped during traversal |
| Random access | Possible by index | Not an intended use case |
| Multiple iterations | Possible as long as the list exists | Do not do this; a cursor provides a single iterator for consumption |
| Dependency on JDBC resources after return | Results are normally already materialized | Yes, throughout traversal |
| Closing obligation | No close operation on a list | Must close the cursor within proper session/transaction scope |
| Memory | Grows with all retained results | Can stay lower if driver fetches in batches and application does not accumulate |

A Cursor is neither a `java.util.stream.Stream` nor an API pagination token. It is an object bound to reading a result set within the current process.

```text
Mapper returns Cursor
      |
      v
Iterator fetches next element
      |
      v
Read/map data from ResultSet
      |
      v
Application processes and drops reference when no longer needed
```

The SQL statement may already be prepared and executed when the mapper is called. Laziness here does not mean the database only starts working upon the first `next` call, nor does it guarantee the driver has not buffered data ahead.

## 2. Resource hierarchy to preserve

```text
Transaction or SqlSession scope
  |
  +-- JDBC Connection
        |
        +-- Statement
              |
              +-- ResultSet
                    |
                    +-- Cursor/iterator reading results
```

Closing the cursor primarily ends the result-reading resources it manages. Returning the connection to the pool also depends on the session and transaction. Therefore, do not treat `cursor.close()` as a substitute for completing the entire session or transaction.

Conversely, ending the session first typically renders the cursor unusable, even if the cursor variable still exists in Java.

All three exit paths must be handled:

- Reading through all results.
- Stopping early per business logic.
- Exceptions during reading or processing a row.

`try-with-resources` enforces scoped closing across all three cases.

## 3. Mapper and simple result mapping

Example using an orders table with columns `id`, `tenant_id`, `status`, `total_amount`. The DTO retains only the fields needed for export to minimize object overhead.

```java
package example.orders;

import java.math.BigDecimal;

public class OrderExportRow {
    private long id;
    private BigDecimal totalAmount;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

Mapper interface:

```java
package example.orders;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface OrderExportMapper {
    Cursor<OrderExportRow> scanPaidOrders(@Param("tenantId") long tenantId);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.OrderExportMapper">
    <resultMap id="exportRowResult" type="example.orders.OrderExportRow">
        <id property="id" column="id"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <select id="scanPaidOrders"
            resultMap="exportRowResult"
            resultSetType="FORWARD_ONLY"
            fetchSize="500"
            useCache="false">
        SELECT id, total_amount
        FROM orders
        WHERE tenant_id = #{tenantId}
          AND status = 'PAID'
        ORDER BY id ASC
    </select>
</mapper>
```

Options to understand:

- `FORWARD_ONLY` suits forward-only traversal without requiring backward scrolling on the result set.
- `fetchSize=500` is a fetch hint to the driver, not a limit on total returned rows.
- `useCache=false` signals this query is not intended to reuse lists via second-level cache; the `queryCursor` path does not read/write the result cache like regular queries returning `List`.
- `ORDER BY` provides a stable order suited to the task; it still needs appropriate indexes and execution plans.

Cursor does not automatically fix a slow join query, missing index, or selecting unnecessary columns.

## 4. Plain MyBatis: close Cursor before SqlSession

With a plain MyBatis factory configured for JDBC transactions, session and cursor can be opened in the same scope:

```java
public long exportPaidOrders(
        SqlSessionFactory sqlSessionFactory,
        long tenantId,
        Writer writer) throws IOException {
    long exportedRows = 0;

    try (SqlSession session = sqlSessionFactory.openSession(false);
         Cursor<OrderExportRow> cursor = session
                 .getMapper(OrderExportMapper.class)
                 .scanPaidOrders(tenantId)) {

        for (OrderExportRow row : cursor) {
            writer.write(Long.toString(row.getId()));
            writer.write(',');
            writer.write(row.getTotalAmount().toPlainString());
            writer.write('\n');
            exportedRows++;
        }
    }

    return exportedRows;
}
```

Required imports include `Writer`, `IOException`, `Cursor`, `SqlSession`, and `SqlSessionFactory`. The example assumes `total_amount` is non-null. Because only two numeric values are written, the example omits CSV escaping rules for text columns.

Resources are closed in reverse declaration order: cursor first, session second. If `writer.write` throws `IOException`, the block still closes both cursor and session.

`openSession(false)` indicates a non-auto-commit session in the plain MyBatis/JDBC model. The factory's actual transaction configuration must still be checked; do not drop this manual `openSession` pattern into a Spring flow and assume it participates in a Spring-managed transaction.

The method receives a `Writer` supplied by the caller and therefore does not close it in the example. The caller owns flushing/closing the writer according to its file or response context. Resource ownership must be clear on both the input data side and the output destination side.

## 5. Do not return a Cursor after the session has closed

Incorrect lifecycle example:

```java
public Cursor<OrderExportRow> loadCursor(SqlSessionFactory factory, long tenantId) {
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(OrderExportMapper.class)
                .scanPaidOrders(tenantId);
    }
}
```

The method returns the cursor object, yet `try-with-resources` has already closed the session before the caller iterates. The Java reference still exists while the underlying resources have ended.

Do not "fix" this by removing `close()` and returning the cursor without a session ownership contract. That trades a closed-resource error for a connection leak risk.

A simpler contract is having the method that opens the resource perform the entire traversal as well, or passing a row-processing callback inside that scope.

## 6. Spring: consume Cursor inside a transaction

With MyBatis-Spring, mappers typically use `SqlSessionTemplate`. Without a transaction covering the traversal, the mapper call's session may end right after the mapper returns; the cursor no longer has resources to continue reading.

The standard pattern is placing both opening and traversing the cursor inside a transactional service method:

```java
package example.orders;

import java.io.IOException;
import java.io.Writer;

import org.apache.ibatis.cursor.Cursor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderExportService {
    private final OrderExportMapper orderExportMapper;

    public OrderExportService(OrderExportMapper orderExportMapper) {
        this.orderExportMapper = orderExportMapper;
    }

    @Transactional(readOnly = true)
    public long exportPaidOrders(long tenantId, Writer writer) throws IOException {
        long exportedRows = 0;

        try (Cursor<OrderExportRow> cursor =
                     orderExportMapper.scanPaidOrders(tenantId)) {
            for (OrderExportRow row : cursor) {
                writer.write(Long.toString(row.getId()));
                writer.write(',');
                writer.write(row.getTotalAmount().toPlainString());
                writer.write('\n');
                exportedRows++;
            }
        }

        return exportedRows;
    }
}
```

The service must be a Spring bean invoked through an appropriate transaction proxy, and the transaction manager must manage the datasource used by the mapper. Self-invocations within the same object do not automatically pass through the proxy under standard proxy mechanics.

Do not manually call `commit`, `rollback`, or `close` on `SqlSessionTemplate`. In the example, the code only closes the cursor it opened; Spring manages the session and transaction.

`IOException` is a checked exception. For a read-only method, rollback rules do not revert bytes already written externally. If database writes are added to the same method, redesign boundaries and rollback rules rather than assuming all exceptions behave identically.

### 6.1. Annotating a method that returns a Cursor is still not enough

The following example remains problematic:

```java
@Transactional(readOnly = true)
public Cursor<OrderExportRow> openCursor(long tenantId) {
    return orderExportMapper.scanPaidOrders(tenantId);
}
```

The method's transaction can end immediately upon returning the cursor. If the caller iterates afterward without an active enclosing transaction, resources are no longer within the required scope.

The transaction boundary must cover the entire consumption process, not merely the call creating the cursor.

## 7. Asynchronous callbacks and response streaming

A controller may return an export callback that the framework executes after the controller method returns. Placing `@Transactional` around callback creation does not guarantee the transaction stays alive when the cursor is traversed.

With Spring MVC's `StreamingResponseBody`, the right idea is invoking a transactional service from inside the callback:

```java
return outputStream -> {
    Writer writer = new BufferedWriter(
            new OutputStreamWriter(outputStream, StandardCharsets.UTF_8));

    orderExportService.exportPaidOrders(tenantId, writer);
    writer.flush();
};
```

This snippet illustrates the callback portion; `tenantId` must be resolved and validated against the application's access context. The injected service is a Spring bean, and the transactional call happens on the thread actually reading the data.

Do not open a cursor on the request thread and hand it off to another task for traversal. Cursor, session, and thread-bound JDBC transactions are not a resource bundle you can freely pass across threads.

If the client disconnects, writing may fail. The `try-with-resources` block in the service must guarantee cursor closure; exiting the transaction scope continues releasing the session and connection via Spring infrastructure.

Bytes already received by the client cannot be rolled back by a JDBC transaction. If a complete export artifact is required before delivery, a background job that generates the file before download may be needed instead of streaming directly over one long request.

## 8. fetchSize and driver conditions

Cursor avoids having MyBatis build a large list, yet the driver can still load many or all results if appropriate fetch conditions are not met.

With PostgreSQL JDBC, batched cursor fetching typically requires a positive fetch size, a connection not in auto-commit mode, and suitable result set conditions. A bare `fetchSize=500` should not be taken as proof that 500 is the maximum number of rows in memory across the entire pipeline.

Other drivers have their own mechanisms and options. When using MySQL or another DBMS, verify the cursor/streaming modes supported by the exact driver version in use instead of copying PostgreSQL settings verbatim.

Practical verification steps include:

- Using a result set large enough to observe differences.
- Monitoring heap and how it changes during reads.
- Observing fetch round trips or JDBC activity appropriate to the driver.
- Checking actual auto-commit state and transaction boundaries.
- Measuring the impact of different fetch size values on latency and memory.

Small fetch sizes can increase round trips; large fetch sizes can increase buffering. There is no universal optimal value for every row size and network latency.

## 9. A Cursor can only be consumed once

A cursor backs a single iterator. Do not write code like this:

```java
for (OrderExportRow row : cursor) {
    validate(row);
}

for (OrderExportRow row : cursor) {
    write(row); // Not a list that can be re-iterated from the start.
}
```

If each row needs validation before writing, do both in the same loop. If two full passes over the data are required, re-query or use an intermediate store with bounded capacity.

Do not use `parallelStream` to turn a cursor directly into concurrent processing. JDBC reads must respect lifecycle and order; if a parallel pipeline is desired, introduce a bounded buffer layer and explicitly design ownership of reading, error handling, and resource closure.

## 10. Early exit and Cursor state

Example stopping after a set number of rows:

```java
try (Cursor<OrderExportRow> cursor = mapper.scanPaidOrders(tenantId)) {
    int processed = 0;
    for (OrderExportRow row : cursor) {
        process(row);
        processed++;
        if (processed == 1000) {
            break;
        }
    }
}
```

`break` only exits the loop; the `try-with-resources` block then closes the cursor. There is no need to drain millions of remaining rows just to release resources.

Key status methods:

| Method | Meaning to understand |
|---|---|
| `isOpen()` | Cursor is in open state for traversal; may not be true immediately upon creation before reading starts |
| `isConsumed()` | Results have been completely consumed during reading |
| `getCurrentIndex()` | Index of the currently read element; without an offset, before reading it is -1 |

Closing early does not mean fully consumed. `isConsumed()` can remain false after intentionally stopping midway.

Do not use `isOpen()` as the sole condition for deciding whether to enter the loop. A newly created cursor may not have transitioned to the open state yet even though it is completely valid to iterate.

## 11. ResultMaps with collections require matching result ordering

Reading a flat DTO is usually easier to control than reading a large parent-child graph. When a `resultMap` contains a collection from a join result, MyBatis needs to know when a parent object has received all its child rows.

Under the cursor contract for this type of mapping, rows must be sorted by the result map's identity keys with `resultOrdered=true` declared appropriately:

```xml
<select id="scanOrdersWithLines"
        resultMap="orderWithLines"
        resultOrdered="true"
        resultSetType="FORWARD_ONLY"
        fetchSize="500">
    SELECT o.id AS order_id,
           l.id AS line_id,
           l.quantity
    FROM orders o
    LEFT JOIN order_line l ON l.order_id = o.id
    ORDER BY o.id, l.id
</select>
```

`orderWithLines` must declare parent/child identifiers and corresponding mappings. `resultOrdered=true` is an assertion that the data is already ordered so rows of each group appear contiguously; it does not inject `ORDER BY` into SQL.

If rows of the same parent are interleaved, this flag cannot fix the ordering automatically. Likewise, a single order with an enormous number of line items can still build a large object graph even when streaming one order at a time via a cursor.

If the goal is row-by-row export, a flat DTO per row is often more suitable than assembling full collections.

## 12. Avoid N+1 and nested queries during traversal

A cursor mapper reading many orders where each row triggers a query for customer or line items can create N+1 queries. Nested queries can also interact with caches and resources of the same session.

Some drivers do not permit freely executing other operations on the same connection while a result set is being read. Therefore, do not assume you can traverse a cursor while invoking arbitrary read/write mappers on the same connection without side effects.

Consider:

- Joins or DTOs containing all needed fields.
- Bounded batch lookups with explicit resource design.
- Splitting into page/batch reads when complex concurrent reads and writes are required.
- Avoiding lazy loading that triggers SQL after objects have left the session scope.

While the cursor path itself does not hold regular result lists in the query cache, spawned nested queries still carry their own cache mechanics and costs. Do not use "we used Cursor" as a blanket claim to skip measuring SQL.

## 13. Memory can still grow if the application accumulates rows

Example that defeats the main benefit:

```java
List<OrderExportRow> allRows = new ArrayList<>();
for (OrderExportRow row : cursor) {
    allRows.add(row);
}
```

A cursor cannot release objects that the application keeps referencing. Likewise, an unbounded queue, large response buffer, or aggregator storing all data can still cause heap growth proportional to row count.

Design processing with bounded retained data: stream row by row, aggregate with small state, or use bounded batches. For large columns like long text or binary data, select them only when the task actually needs them.

## 14. Cost of holding connections and transactions long-term

A slowly traversed cursor typically holds a connection open throughout that duration. If exporting to a slow client, connection hold time can far exceed the time the database spent finding the results.

Monitor:

- Connection hold duration and active connection count.
- Read transaction duration and its impact on the database.
- Timeouts at statement, network, and application layers.
- Amount of data buffered waiting to be written downstream.
- Behavior when a job is canceled or the client disconnects.

Do not grow the pool indefinitely to compensate for every export request holding a connection for a long time. Consider limiting concurrency, moving to background jobs, or reading via keyset pages when consistency requirements permit.

Cursor does not automatically create a snapshot under all conditions; visible data depends on the SQL query and the database's isolation/transaction behavior.

## 15. Distinguishing MyBatis Cursor from pagination cursors

| Concept | MyBatis Cursor<T> | Keyset pagination cursor token |
|---|---|---|
| Where does it live? | Java object bound to open resources | Value passed between calls |
| Holds connection while waiting for next call? | Yes, during traversal | Typically does not hold a connection across requests |
| Can it be sent to a client for later use? | No | Yes, per API contract |
| Resumable after process restart? | Not via this object itself | Possible with suitable keys/checkpoints |

If a task must resume after failures, `getCurrentIndex()` does not automatically serve as a stable SQL checkpoint. Persist appropriate business keys or resumption points and handle potential duplicates per design.

Do not blindly retry an entire partial export stream without accounting for rows or bytes already processed by the receiver.

## 16. Testing lifecycle and resource release

A meaningful test requires a representative driver/database and enough data to expose issues. Mocking `Cursor` does not verify fetch size or returning connections to the pool.

Scenarios to test:

| Scenario | Expectation |
|---|---|
| Full traversal | Correct row count/order; resources properly closed |
| Zero rows | Clean exit without errors assuming at least one element |
| Early exit via break | Cursor closes and session/transaction complete cleanly |
| Consumer throws exception | Resources are still released |
| Writer throws IOException | Cursor/connection not retained after scope exits |
| Cursor escaping session | Test demonstrates this is an invalid contract to avoid |
| Service called via Spring proxy | Transaction covers entire traversal |
| Export callback | Transaction opens on the thread executing the callback, not just callback creation |
| Large result set | Heap does not grow with total row count if pipeline does not accumulate |
| ResultMap with collection | Correct parent/child grouping with suitably ordered data |

When observing the pool, measure after the entire transaction scope completes. While the cursor may have closed, if the transactional method is still running, the connection may still belong to the transaction; that alone does not prove a leak.

If tests run inside a long-lived test transaction, it can mask the fact that the real service lacks proper boundaries. Design tests matching runtime call flows and test error paths, not just happy-path loops.

## 17. Usage principles

Open and consume a cursor within the same session/transaction scope, close it with `try-with-resources`, and do not pass it out to code lacking valid resources. Verify the driver's actual fetch mode rather than relying solely on `fetchSize` in XML.

Keep DTOs and processing pipelines lean, monitor connection hold times, and choose batch-reading alternatives when checkpoints or avoiding long transactions are needed. When resource ownership is explicit, Cursor enables handling large results without forcing MyBatis to materialize an entire list in memory.