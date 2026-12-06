# Using ResultHandler to Process Results on Demand

`ResultHandler` lets application code process results as MyBatis reads and maps the `ResultSet`, rather than requiring MyBatis to build a full `List` before processing begins. It fits tasks like data export, aggregation, or forwarding each record to a memory-bounded consumer.

However, having a callback does not mean the entire query is streaming at every layer. The JDBC driver may buffer results; the result map may retain an object graph; the handler itself may accumulate results. The reading path, processing logic, and resource lifecycle must all be designed together.

## 1. Contract of ResultHandler and ResultContext

Core API:

```java
public interface ResultHandler<T> {
    void handleResult(ResultContext<? extends T> context);
}
```

`ResultContext` provides:

| Method | Meaning |
|---|---|
| `getResultObject()` | The result object currently supplied to the callback |
| `getResultCount()` | Number of results delivered up to the current callback invocation; starts at 1 |
| `stop()` | Requests MyBatis to stop processing further results |
| `isStopped()` | Indicates whether a stop has been requested |

In standard usage, the callback executes synchronously on the thread running the mapper. The mapper method returns only after MyBatis finishes processing, is stopped, or encounters an error.

`ResultHandler` does not automatically spawn a background worker and does not automatically propagate transactions to another thread.

## 2. Mapper returning void and accepting a handler

Example scanning active products:

```java
package com.example.catalog.persistence;

import com.example.catalog.model.ProductRow;
import org.apache.ibatis.session.ResultHandler;

public interface ProductMapper {
    void scanActive(ResultHandler<ProductRow> handler);
}
```

Simple DTO:

```java
package com.example.catalog.model;

public class ProductRow {
    private Long id;
    private String name;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

XML:

```xml
<mapper namespace="com.example.catalog.persistence.ProductMapper">
    <resultMap id="productRowMap"
               type="com.example.catalog.model.ProductRow">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
    </resultMap>

    <select id="scanActive"
            resultMap="productRowMap"
            resultSetType="FORWARD_ONLY"
            fetchSize="500"
            useCache="false">
        SELECT id, name
        FROM product
        WHERE active = TRUE
        ORDER BY id ASC
    </select>
</mapper>
```

The SQL uses a PostgreSQL-style boolean predicate; adjust if the schema or database system uses a different representation. A fetch size of 500 is merely an illustrative hint.

`ResultHandler` is a special parameter recognized by MyBatis. It is not a value to bind with `#{handler}` in SQL. If filters are needed, declare additional business parameters with `@Param` as in regular mappers.

## 3. Why must the result type be specified explicitly?

The `scanActive` method returns `void`, so MyBatis cannot infer the result type from a `List<ProductRow>` return type. XML must specify an appropriate `resultMap` or `resultType`.

With annotations, declare the type or result map explicitly, for example:

```java
@org.apache.ibatis.annotations.Select("""
    SELECT id, name
    FROM product
    WHERE active = TRUE
    ORDER BY id ASC
    """)
@org.apache.ibatis.annotations.ResultType(ProductRow.class)
@org.apache.ibatis.annotations.Options(
    resultSetType = org.apache.ibatis.mapping.ResultSetType.FORWARD_ONLY,
    fetchSize = 500,
    useCache = false
)
void scanActive(org.apache.ibatis.session.ResultHandler<ProductRow> handler);
```

Text block syntax requires a supporting Java version. `@ResultMap` is also an option when referencing a complex defined mapping.

Do not treat the generic `ResultHandler<ProductRow>` as a substitute for mapped statement result metadata. Without the required metadata, a void mapper using a handler may be rejected at execution time.

## 4. A handler retains only necessary state

Example handler forwarding each record to a `Consumer` and counting successfully forwarded records:

```java
package com.example.catalog.export;

import java.util.function.Consumer;
import com.example.catalog.model.ProductRow;
import org.apache.ibatis.session.ResultContext;
import org.apache.ibatis.session.ResultHandler;

public class ProductExportHandler implements ResultHandler<ProductRow> {
    private final Consumer<ProductRow> sink;
    private long processed;

    public ProductExportHandler(Consumer<ProductRow> sink) {
        this.sink = java.util.Objects.requireNonNull(sink);
    }

    @Override
    public void handleResult(ResultContext<? extends ProductRow> context) {
        sink.accept(context.getResultObject());
        processed++;
    }

    public long getProcessed() {
        return processed;
    }
}
```

The handler does not retain a list of all results. It only holds a counter and a reference to the consumer.

Spring service:

```java
@org.springframework.stereotype.Service
public class ProductExportService {
    private final ProductMapper mapper;

    public ProductExportService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(readOnly = true)
    public long export(java.util.function.Consumer<ProductRow> sink) {
        ProductExportHandler handler = new ProductExportHandler(sink);
        mapper.scanActive(handler);
        return handler.getProcessed();
    }
}
```

Imports are added per project packages. The method must be invoked through a Spring bean so the transaction annotation takes effect under standard proxy semantics.

Create a separate handler per export because the handler holds `processed` state. Do not register a stateful handler like this as a shared singleton across concurrent exports without redesigning its state handling.

## 5. Do not rebuild a large List inside the callback

The following pattern forfeits most of the handler's benefits:

```java
List<ProductRow> all = new java.util.ArrayList<>();
mapper.scanActive(context -> all.add(context.getResultObject()));
```

The application still retains every object in `all`, merely moving list creation from MyBatis into application code.

Also check whether the downstream consumer accumulates data. A `Consumer` pushing every record into an unbounded queue, or a writer buffering all output in a `StringBuilder`, can still grow memory proportionally to total results.

To keep resources bounded, control:

- The number of records retained by the handler.
- Downstream queue or buffer capacity.
- Individual object size and large fields per row.
- Memory consumed by the driver and result mapping.

Not holding a big `List` in the service is only one piece of the picture.

## 6. Batching in small chunks when the consumer expects batches

If the sink accepts batches, maintain a buffer with an explicit maximum size:

```java
List<ProductRow> buffer = new java.util.ArrayList<>(200);

mapper.scanActive(context -> {
    buffer.add(context.getResultObject());
    if (buffer.size() == 200) {
        batchSink.accept(List.copyOf(buffer));
        buffer.clear();
    }
});

if (!buffer.isEmpty()) {
    batchSink.accept(List.copyOf(buffer));
    buffer.clear();
}
```

`batchSink` in the example has type `Consumer<List<ProductRow>>`. Copying the list prevents the sink from holding onto `buffer` itself and seeing it mutated by `clear()`; this is a shallow collection copy, not a deep copy of `ProductRow` instances.

If the sink processes asynchronously and queues multiple batches, total memory can still grow. Enforce bounds on pending batches and propagate errors from the sink back to the reading task.

If `batchSink.accept` throws an exception, buffered items past the failure point must not be considered successfully processed. Progress and retry contracts must rely on batches acknowledged by the sink, not merely callbacks received.

## 7. Stopping early with ResultContext.stop()

Example processing at most 1,000 results:

```java
mapper.scanActive(context -> {
    ProductRow row = context.getResultObject();
    sink.accept(row);

    if (context.getResultCount() >= 1000) {
        context.stop();
    }
});
```

The 1,000th row has already been delivered to the callback and processed before stopping. MyBatis will not continue the result-processing loop as it would without a stop request.

`stop()` does not:

- Add LIMIT to the sent SQL.
- Guarantee the database only processed 1,000 rows.
- Roll back the transaction.
- Undo files or messages already produced by the sink.
- Represent a business failure.

If stopping is normal, the method can complete normally and the transaction finishes per current policy. If the transaction must roll back on failure, throw an exception or use appropriate transaction APIs.

When you know upfront that only N rows are needed, limiting in SQL usually expresses the intent better than stopping inside a callback. `stop()` is useful when the stop condition depends on runtime processing or cancellation.

## 8. Handler does not guarantee row-by-row driver reads

To genuinely reduce memory, the driver must deliver results suitably. Relevant conditions may include:

| Factor | What to verify |
|---|---|
| `fetchSize` | Does the driver honor this hint, and what does it specifically mean? |
| ResultSet type | Is it suited for unidirectional forward traversal? |
| Auto-commit and transaction | Does the driver require an active transaction for cursor/batched fetching? |
| Connection parameters | Are special buffering or cursor flags required? |
| Row size | Can individual rows contain BLOBs or very large content? |

No single fetch size guarantees streaming across all drivers. Nor does `FORWARD_ONLY` automatically mean zero full buffering.

For instance, a JDBC cursor setup may require an open transaction throughout reading. A Spring transaction in the service helps manage lifecycle, yet must still be verified against the target driver and database.

When evaluating memory, use realistic data and observe both heap usage and fetch behavior—not solely the number of items retained by the handler.

## 9. Resource lifecycle spans callback execution

During a synchronous mapper call, the statement and result set remain active while the handler runs. The connection can stay held until the session or transaction finishes under the active management mechanism.

With Spring, consume the callback within the designed service boundary. Do not close the session, template, or connection from inside the callback.

If the sink is a caller-owned `Writer`, stream, or client, define who closes it. MyBatis does not automatically close resources referenced by the handler.

A slow sink can prolong connection and transaction hold times. For example, making slow HTTP calls per row ties scan speed to network latency while JDBC resources stay held.

When holding a long transaction is unacceptable, split the work into keyset/cursor SQL batches using shorter transactions. That requires checkpoint design and consistency policies; it differs from one continuous query with a handler.

## 10. Exceptions and side effects already performed

`handleResult` declares no checked exceptions in its signature. If writing output can throw `IOException`, application code should wrap it per contract—for example as `UncheckedIOException`—and let the failure propagate out.

Do not catch and swallow write errors so the task still reports success. Doing so causes read counts and successfully exported counts to diverge.

In a Spring transaction, a propagating runtime exception can trigger JDBC transaction rollback under default rules. However, rollback does not delete bytes already written to a file, retract HTTP requests, or undo messages already sent by the sink.

For retryable tasks, define:

1. Which records or batches succeeded.
2. Whether replay is possible without creating duplicates.
3. When checkpoints are persisted.
4. How partial outputs are identified or discarded.

A handler only provides a result-consumption hook; it does not build an exactly-once processing system on its own.

## 11. Do not retain ResultContext for deferred processing

`ResultContext` is a MyBatis-managed callback context. Do not pass the context object itself to an asynchronous task to read later:

```java
// Do not retain context for use after the callback returns.
executor.submit(() -> process(context.getResultObject()));
```

The context can be reused or mutated as MyBatis advances to the next result. Moreover, the reading thread's transaction does not automatically propagate to the task.

If decoupling processing is truly required, extract the needed data immediately inside the callback and pass a DTO with clear ownership into a bounded queue. Ensure mechanisms exist for awaiting completion, propagating errors, cancellation, and managing connection hold times when the queue fills.

Copying references to local variables only avoids retaining `context`; it does not deep-copy the DTO or solve all thread-safety concerns.

## 12. Avoid arbitrary secondary queries or writes inside the handler

A callback like this can trigger N+1 queries:

```java
mapper.scanActive(context -> {
    ProductRow row = context.getResultObject();
    Detail detail = detailMapper.findByProductId(row.getId());
    sink.accept(combine(row, detail));
});
```

Beyond increasing SQL count, issuing a new query while a result set is being read may be incompatible with driver streaming modes on the same connection. Some drivers or configurations disallow running another statement while a streaming result is open, or alter buffering behavior.

Batch writes inside a callback should also not be assumed safe by default. They can interact with flushes, locks, and the connection serving the read query.

If extra data is needed, consider an adequate projection, grouped queries, or a clearly bounded batch workflow. Measure query counts and test on the actual driver.

## 13. Nested result maps may be incomplete at callback time

A parent object with child collections can span multiple SQL rows before being fully assembled. Callbacks should not assume that every time an object arrives, all associations and collections are complete across all configurations.

MyBatis enforces safety checks involving custom handlers and nested result mapping. If the statement genuinely returns rows grouped properly by parent object, `resultOrdered=true` helps declare that condition to the result processor. Yet this attribute does not sort data itself; the SQL must have a matching ORDER BY, and parent groups must not be scattered.

Do not disable safety checks merely to silence errors without verifying object graph completeness.

For exports or large scans, a flat DTO per row is usually far easier to manage than large nested collections. If N complete parent objects are needed, fetch parents in batches and load child data intentionally.

## 14. Caching and ResultHandler

Do not expect a call with a custom handler to warm or reuse the query result cache like a regular mapper returning `List`. The query caching mechanism accounts for handler presence and does not offer the same result reuse contract for callback flows.

Setting `useCache=false` on scan statements explicitly communicates the intent not to use the second-level cache on this read path. It is not a switch for driver streaming, nor does it replace controlling the local cache for other queries in the same session.

If a handler runs many nested queries, those queries can still create their own cache entries and increase memory. This is another reason to keep the scan path simple.

## 15. Comparison with List and Cursor

| Result delivery | Consumption model | What to manage |
|---|---|---|
| `List<T>` | Receive a list after query/mapping completes | Memory proportional to retained results |
| `ResultHandler<T>` | MyBatis invokes synchronous callback during processing | Sink, callback errors, resource hold duration |
| `Cursor<T>` | Caller actively iterates and pulls data | Cursor/session lifecycle and resource closing |

`ResultHandler` is convenient when all processing fits within one service call, whereas `Cursor` fits when expressing traversal via an iteration API is preferred. Both still depend on driver behavior and mapping design to achieve memory goals.

If only a small page is needed, SQL LIMIT with a bounded `List` can be simpler. A handler is not mandatory for every list query.

## 16. Testing what the handler actually needs to guarantee

A test suite should cover:

- Every flat record is processed exactly once in the SQL-defined order.
- `getResultCount()` and success counters are interpreted accurately.
- `stop()` halts after the desired condition and is not treated as rollback.
- Exceptions from the sink propagate out so the task does not report false success.
- Buffers or queues do not grow unbounded.
- The driver does not unexpectedly buffer the full dataset on realistic data.
- Resources are released on completion, early stop, and error.
- Nested mappings, if used, produce complete object graphs per contract.

Do not merely mock the mapper and invoke the callback manually to claim streaming works. Unit tests can verify buffer or sink logic, but fetch behavior and JDBC lifecycle require integration tests.

A solid ResultHandler design keeps processing close to where data is read, drops references once items are handled, and defines clear contracts for stopping and errors. Combined with appropriate SQL, a verified driver configuration, and reasonably scoped transactions, a handler makes large-query processing predictable.