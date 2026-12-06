# Managing Resources When Processing Results with Cursor

MyBatis's `Cursor<T>` allows iterating results as data is fetched, instead of requiring a fully materialized `List<T>` before returning. In exchange, a cursor may still depend on an open `ResultSet`, statement, connection, and `SqlSession` throughout iteration.

The key rule is keeping the session alive for the entire cursor-processing scope, then closing both the cursor and the session upon completion, early termination, or error. A cursor is not a collection detached from the database.

## 1. Which resources does a Cursor remain tied to?

```text
Processing unit
    -> SqlSession
        -> JDBC Connection / transaction
            -> Statement
                -> ResultSet
                    -> Cursor<T> iterated incrementally
```

The diagram shows lifecycle relationships, not class inheritance. When the session closes, the resources needed to keep fetching rows may already be released. Returning a cursor outward and then closing the session does not produce an independent dataset.

| Object | Application code responsibility |
| --- | --- |
| Cursor | Iterate within valid scope and close when no longer needed |
| Manual session | Keep open during iteration, close after unit of work |
| Transaction | Establish consistent read window and commit/rollback if writes exist |
| Connection pool | Issue/return connections per usage lifecycle; does not automatically know when business logic finishes processing data |

Closing the cursor does not mean all responsibilities of the session and transaction have ended. Conversely, closing the session renders the cursor no longer valid for continuing to read.

## 2. A mapper returning Cursor

Example using Java 17 with a flat record:

```java
package example.model;

import java.math.BigDecimal;

public record ProductRow(Long id, String displayName, BigDecimal unitPrice) {
}
```

Mapper:

```java
package example.persistence;

import example.model.ProductRow;
import java.math.BigDecimal;
import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.cursor.Cursor;
import org.apache.ibatis.mapping.ResultSetType;

public interface ProductCursorMapper {

    @Select("""
        SELECT id, display_name, unit_price
        FROM product
        ORDER BY id
        """)
    @ConstructorArgs({
        @Arg(id = true, column = "id", javaType = Long.class),
        @Arg(column = "display_name", javaType = String.class),
        @Arg(column = "unit_price", javaType = BigDecimal.class)
    })
    @Options(fetchSize = 500, resultSetType = ResultSetType.FORWARD_ONLY)
    Cursor<ProductRow> scanProducts();
}
```

`Cursor` here is `org.apache.ibatis.cursor.Cursor`, not `java.sql.ResultSet` and not `java.util.stream.Stream`.

Constructor mapping specifies how `ProductRow` is instantiated. `ORDER BY id` defines processing order. `fetchSize = 500` is a hint to the driver, not a guarantee that exactly 500 objects reside in memory.

## 3. Resource management pattern with try-with-resources

```java
package example.service;

import example.model.ProductRow;
import example.persistence.ProductCursorMapper;
import java.io.IOException;
import java.util.Objects;
import java.util.function.Consumer;
import org.apache.ibatis.cursor.Cursor;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductScanner {
    private final SqlSessionFactory factory;

    public ProductScanner(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public long processAll(Consumer<ProductRow> sink) throws IOException {
        Objects.requireNonNull(sink, "sink is required");

        try (SqlSession session = factory.openSession();
             Cursor<ProductRow> cursor = session
                     .getMapper(ProductCursorMapper.class)
                     .scanProducts()) {
            long processed = 0;
            for (ProductRow row : cursor) {
                sink.accept(row);
                processed++;
            }
            return processed;
        }
    }
}
```

Both session and cursor are declared as resources. Java closes them in reverse order: cursor first, session second. If creating the cursor fails after the session opened, the session is still closed upon exiting the block.

`Cursor` implements `Closeable`, so closing can involve `IOException`; the example method declares this exception. Calling code must handle or propagate it per application contract.

`sink` should not accumulate every `ProductRow` into a large list if the goal is bounding memory. A cursor reduces the need to materialize a list at the read step; it does not prevent the consumer from accumulating all data itself.

`processed` increments after the consumer finishes an element. It is the count of elements the application has successfully processed at that point, not a guaranteed total row count of the query.

## 4. Anti-pattern: returning a cursor after the session closes

```java
public Cursor<ProductRow> openProducts() {
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(ProductCursorMapper.class).scanProducts();
    }
}
```

When the method returns, the `try` block has already closed the session. The caller receives a cursor without the resource scope needed to fetch further data.

Do not fix this by removing `try` and never closing the session. That only trades a closed-resource error for a risk of holding unmanaged resources.

An easy-to-control approach is keeping the entire loop inside the method that owns the session, like the `processAll` pattern. If the API must transfer ownership outward, use an abstraction that clearly carries both the resource and closing responsibility; simply returning a cursor without specifying who holds the session is not enough.

## 5. Early termination must still close resources

You do not have to iterate the entire cursor to close it. You can process some rows and stop within the same resource scope:

```java
try (SqlSession session = factory.openSession();
     Cursor<ProductRow> cursor = session
             .getMapper(ProductCursorMapper.class)
             .scanProducts()) {
    int processed = 0;
    for (ProductRow row : cursor) {
        sink.accept(row);
        processed++;
        if (processed == 100) {
            break;
        }
    }
}
```

`break` only exits the loop; it is not a cursor-closing command. The cursor is closed afterward by `try-with-resources`.

Similarly, an early `return` or an exception in the consumer still passes through the resource-closing step. Do not rely on the garbage collector to decide when connections return to the pool.

If business logic only needs 100 rows, consider limiting directly in SQL suited to the DBMS rather than opening a full query and stopping after 100 elements. Early termination in the application and limiting in the query do not necessarily have the same execution cost.

## 6. Mid-loop exceptions and partial processing

Errors can occur when:

- The driver fetches more data.
- MyBatis converts types or instantiates objects.
- The consumer writes files, transforms data, or calls another component.
- Resources are closed after processing.

Maintaining resource scope guarantees cleanup occurs, but it does not automatically undo already processed rows. If the consumer wrote 50,000 rows to another destination and then failed, rolling back the read transaction does not automatically delete those external side effects.

For jobs that need retrying or resuming, design idempotency, processing state, and resume positions using stable business keys. The cursor's current index is not a durable checkpoint that can be applied to a rerun query after data changes.

If the same unit of work also writes data, manage rollback/commit explicitly. Do not just close the cursor and consider the write transaction handled.

## 7. A Cursor is single-pass

The API exposes state inspection methods such as:

| Method | Observed meaning |
| --- | --- |
| `isOpen()` | Cursor is open to fetch data |
| `isConsumed()` | Results have been completely consumed per cursor lifecycle |
| `getCurrentIndex()` | Element index tracked by the cursor |

A newly created cursor may not yet be in `isOpen() == true` state before the first fetch. Therefore, do not write `if (cursor.isOpen())` as a guard deciding whether to start the loop.

A standard cursor only provides one iterator for a single pass. Do not run two independent `for-each` loops over the same cursor expecting to re-read from the start, and do not try to open multiple iterators to split processing.

Closing early does not mean all results were processed. If business logic needs to distinguish full completion from mid-stream cancellation, record explicit application state instead of merely checking whether the cursor is closed.

## 8. fetchSize is not pagination or an absolute memory cap

`fetchSize` is a fetch-batch hint to JDBC. Actual behavior depends on the driver, connection configuration, and database.

Some drivers require extra conditions to use incremental fetching, such as a specific connection setting or transaction state. A configuration effective for one driver should not be copied verbatim to every DBMS.

| Concept | What it controls |
| --- | --- |
| `fetchSize` | Hint for how the driver fetches batches of rows |
| SQL limit/pagination | Result scope requested by the query |
| Cursor | How the application iterates results within a resource lifecycle |
| Batched commits | Write transaction boundaries; does not arise automatically from fetch size |

Using `Cursor` does not guarantee the driver does not buffer large amounts of data. Nor does it guarantee constant memory across the whole pipeline if result mapping or the consumer accumulates objects.

Observe memory and driver behavior on representative data volumes with actual deployment configuration. Testing only a table with a few rows does not prove effective streaming at scale.

## 9. Keeping session and transaction open throughout reading

A long-running cursor usually holds a connection for that duration. If the consumer processes slowly or waits on the network, the connection can remain held even when the database is not busy sending rows.

Do not close the session, commit, or change connection state mid-loop assuming the cursor will keep working as before. Whether a commit closes a result set depends on holdability and the driver; do not build portable flows on that assumption.

For consistent reads, a long transaction can also hold database snapshots or resources depending on the DBMS mechanism. Isolation and transaction duration must suit reporting/export requirements.

If export workloads can be very long, a keyset-paged reading strategy can allow closing sessions between pages. In return, it does not automatically keep the same data snapshot across all pages. Choose based on consistency requirements; do not treat cursors and pagination as completely interchangeable.

## 10. Be careful with extra SQL emitted during streaming

In some drivers or streaming modes, running another query on the same connection while a result set is open can be restricted. A mapper call inside the consumer or a lazy-loading relation can inadvertently emit additional SQL.

Besides resource restrictions, nested selects can also create N+1 queries. A seemingly simple loop can execute one main query and numerous relation queries.

For data export jobs, a flat projection selecting only required columns is usually easier to evaluate. If a result map has nested collections, check ordering by root key and `resultOrdered` configuration suited to MyBatis's cursor/result-mapping mechanism.

Do not treat each element returned by the iterator as proof that only one physical SQL row or no secondary queries occurred. Object shape and fetch strategy must be verified together.

## 11. Using with MyBatis–Spring

In mapper flows managed by MyBatis–Spring, calling a cursor-returning method without an enclosing transaction/session scope can cause the session to end before the caller iterates the results.

One way to organize this is processing the entire cursor inside a service method with an active transaction:

```java
@org.springframework.transaction.annotation.Transactional(readOnly = true)
public long processProducts(java.util.function.Consumer<ProductRow> sink)
        throws java.io.IOException {
    try (Cursor<ProductRow> cursor = productCursorMapper.scanProducts()) {
        long processed = 0;
        for (ProductRow row : cursor) {
            sink.accept(row);
            processed++;
        }
        return processed;
    }
}
```

This method assumes `productCursorMapper` is injected and the call actually passes through Spring's transaction proxy per application configuration. An internal self-call bypassing the proxy may fail to create the expected transaction.

`readOnly = true` expresses read intent and can affect optimizations/settings depending on the transaction manager. It does not replace the obligation to close the cursor.

Do not return the cursor out of the transactional method and iterate it in the caller: when the method exits, the associated transaction/session may already have ended. Placing the annotation on a "open cursor" method is not enough if the actual loop sits outside that scope.

With Spring-managed sessions, do not manually call `close()` or commit/rollback on the session. The cursor used by the method should still have an explicit closing scope as in the example.

## 12. Cursor and asynchronous processing

Do not open a cursor on the request thread and hand it along with the raw session to a worker for later processing. Cursors, iterators, and raw sessions are not safe resources to share across independent threads.

If workers are needed, each worker should open its own session/cursor and process within its own scope, or enter a suitable service transaction directly inside the worker. The request thread's transaction does not automatically follow when submitting async work.

If you want to decouple reading and processing, you can use a bounded queue/batch design, while still defining who owns the cursor, how it closes when consumers fail, and backpressure limits. Pushing all rows into an unbounded queue merely moves the memory problem to a different structure.

## 13. Cursor or selectList?

| Need | Suitable direction |
| --- | --- |
| Small dataset, needs multiple passes | `selectList` is usually easier to manage |
| Large dataset, single-pass processing, read scope can be kept | `Cursor` may be suitable |
| Need to return data outward after session closes | A materialized result or explicit pagination model |
| Want short work segments with checkpoints | Consider batch/page reading with stable keys |
| Need parallel processing | Design work partitioning and separate session ownership; do not share one cursor |

`Cursor` can reduce the cost of holding a list, at the expense of stricter resource lifecycle demands. Choose it for the shape of the work and data, not merely to swap a Java return type.

## 14. Testing resource lifecycles

An integration test should cover:

1. Iterating all results and verifying row count, order, and mapped values.
2. Empty results still complete and close resources properly.
3. Stopping after a number of rows, verifying the connection is returned when scope ends.
4. Consumer throws an error mid-loop, session/cursor are still closed.
5. Query or mapping errors do not leak connections.
6. With Spring, the loop runs inside a truly active transaction/session.
7. With sufficiently large data, verify memory usage and how the driver fetches rows.

You can observe connection pool metrics before and after runs or use appropriate profiling tools. Do not check only `isConsumed()`: an early-stopped cursor may have been closed properly without being fully consumed, while finishing consumption does not replace closing the session scope.

## 15. Common pitfalls

| Symptom | What to check |
| --- | --- |
| Cursor already closed when caller starts iterating | Session/transaction ended in the method that returned the cursor |
| Connection pool exhausted after many early stops | Cursor or session not closed on `break`/error paths |
| Memory still climbs high | Driver buffering, accumulating result mapping, or consumer retaining data |
| Cannot open iterator a second time | Cursor is single-pass, not a list |
| Error on secondary query inside loop | Driver restricts open result sets on one connection or nested query is unsuitable |
| Worker fails reading after request ends | Resource was opened on another thread/scope and closed |
| Transaction placed yet lifecycle still fails | Loop sits outside transaction or annotation did not take effect via proxy |

Keep the processing method as a resource-owning scope: open session, open cursor, iterate and process, close cursor, then finish session/transaction. With that lifecycle, a cursor becomes a controllable single-pass reading tool rather than a resource-dependent reference passed outward with no owner responsible for closing it.