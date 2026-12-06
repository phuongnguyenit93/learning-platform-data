# Measuring Query and Mapping Costs Across the Entire Request

A SQL query that runs fast in an administration tool does not guarantee that an API using MyBatis will respond quickly. A request also spends time waiting for a connection, building dynamic SQL, binding parameters, transferring data over the network, reading the `ResultSet`, converting types, instantiating objects, loading associations, and serializing the response. If you only measure a single SQL snippet, the application may optimize the wrong part of the workload.

In the **Performance** chapter of the **MYBATIS** module, this lesson establishes a measurement approach from the request boundary down to data-access details. The goal is to separate query count, data volume, and mapping cost, while understanding which measurement intervals are nested so you do not double-count them.

## 1. Start from the Question the Measurement Must Answer

For example: “The order list API has a high p95; is the slowness in the database, waiting on the connection pool, or building the object graph?”

This question is different from “how many milliseconds does the mapper method take?”. A mapper timer is useful, but it is not enough to identify the root cause.

An initial measurement set should answer:

- How many queries and write operations does each request perform?
- What is the total time spent waiting on data along the critical execution path?
- Is there waiting to acquire a connection before SQL runs?
- Is the database slow to process or return data, or is the application spending time reading and mapping?
- How many rows, columns, and objects are created to return how much useful data?
- Are extra queries triggered late by lazy loading or a serializer?

The unit of investigation should be a specific use case, with a defined page size, filter conditions, and concurrent load. “MyBatis is slow” is not yet a testable hypothesis.

## 2. Cost Model Within a Request

For a synchronous execution flow, you can visualize it as:

```text
Receive request
  -> authentication and business processing
  -> acquire connection
  -> build SQL and bind parameters
  -> execute / receive initial results
  -> fetch rows, convert types, and map
  -> additional queries if any
  -> build DTO, serialize, and send response
```

These parts are not always completely separate:

- The driver may buffer more or less data right inside `executeQuery()`.
- Fetching data and mapping row by row often interleave.
- The database server may still be working while the application continues receiving rows.
- Nested selects may run during mapping of the parent object.
- Lazy loading may occur in the service or when the serializer invokes getters.

Therefore, the model is a map for placing measurements, not a formula for summing every timer into total time.

### Wall Time and CPU Time Are Different

Wall time measures the elapsed time that the caller has to wait. CPU time measures the time the CPU actually spends executing work for a thread or task.

A mapping interval with high wall time may include waiting on network fetches, scheduling delays, or GC impact; you cannot conclude that all of it is reflection CPU cost. To conclude CPU or allocation costs, you need a profiler or an appropriate measurement method.

### Requests With Concurrency Must Consider the Critical Path

Two queries running concurrently, each taking 100 ms, do not necessarily make the request wait 200 ms. The sum of span durations can exceed the request duration. With tracing, examine the execution path that determines when the response completes, along with overlap and wait time between steps.

## 3. Observation Layers and the Meaning of Each Timer

| Measurement Point | Typically Includes | Should Not Infer Directly |
| --- | --- | --- |
| HTTP or outermost task | All processing within the chosen boundary | That all time is database time |
| Service/use case | Orchestration, data access, DTO creation within the method | Includes serialization if serialization happens after the method |
| Mapper method | Proxy and the MyBatis access portion of the call | That the database processed for exactly that duration |
| `Executor.query` | Much of MyBatis work, potentially including cache, connection, SQL, and mapping | That there is always one JDBC round trip |
| `Statement.execute...` | Driver execution and receiving results per driver behavior | That all data has already been read |
| `ResultSetHandler.handleResultSets` | Reading ResultSet, type conversion, mapping, and possibly nested selects | That all of it is pure mapping CPU |
| Connection pool | Waiting for a connection, active/idle/pending connection counts | That a specific SQL query is the sole cause |
| Database | Plan, server time, locks/waits, row counts | That it includes all Java and network costs |

Timer names must describe the actual boundary. If you measure `handleResultSets`, naming it something like `resultset.handle.duration` is more accurate than calling it `pure.mapping.cpu` right away.

## 4. Do Not Double-Count Nested Measurement Intervals

Suppose a trace of a synchronous call has the following illustrative intervals:

| Interval | Hypothetical Duration |
| --- | ---: |
| Entire request | 210 ms |
| Mapper call | 175 ms |
| Connection wait inside mapper | 48 ms |
| Initial statement execution | 72 ms |
| Subsequent result reading and mapping | 51 ms |
| Remaining work inside mapper | 4 ms |

In this example, 175 ms already contains 48 + 72 + 51 + 4 ms. Do not add them again on top of 210 ms.

The 35 ms difference between the request and the mapper is the time outside the mapper interval in that simple synchronous case, not automatically serialization. You need timers for the relevant segments to assign responsibility accurately.

In practice, if a `StatementHandler.query` timer already includes `ResultSet` processing, then that timer overlaps with `ResultSetHandler.handleResultSets`. Do not take the two values and treat them as disjoint parts.

When computing the exclusive time of a span, you must subtract the union of the appropriate child intervals, rather than simply subtracting their sum if child intervals can overlap. Tracing or a profiler handles this better than manual subtraction from disconnected logs.

## 5. Count Queries Before Optimizing Individual Queries

An API can be slow because of 51 small queries instead of one large query.

Illustrative example:

```text
1 query fetching 50 orders
50 queries fetching customer details for each order
```

If you only look at the first query, it may appear very fast. However, the total request time suffers from many round trips and repeated mapping.

For each request, record:

- Number of mapper/statement calls by operation type.
- Number of actual JDBC executions when an appropriate observation mechanism is available.
- How many times the same statement repeats.
- Which queries originate from nested selects or lazy loading.

The number of `Executor.query` calls does not necessarily equal the number of SQL executions on the database, because caching may serve results. Conversely, measuring only one type of mapper call may miss queries triggered by another mechanism or background tasks. Name counters after the exact event being counted.

For N+1, a fix may be batching queries by a set of IDs, using a JOIN, or using a different projection. You must re-measure row counts and mapping cost: a JOIN can reduce round trips, yet sharply increase duplicate rows and bandwidth when combining multiple collections.

## 6. Measure Data Volume and Mapping Work

Query duration is affected by both row count and row width. A query returning 100 rows with large text columns is very different from 100 rows containing only an ID and status.

Useful quantities:

| Quantity | Helps Detect |
| --- | --- |
| JDBC rows read | Row-multiplying JOINs or ineffective pagination |
| Root objects returned | Business data shape |
| Child objects created | Object graph cost |
| Column count and large data types | Transferring unnecessary data, expensive conversions |
| Response size | Ratio of data read to data used |
| Allocation rate and GC | Memory pressure from materialization |
| CPU profile of TypeHandler/mapper | CPU-intensive type conversion, parsing, or custom logic |

A `List.size()` only tells you the number of elements in that list. It does not count the JDBC rows read when a `resultMap` collapses multiple JOIN rows into one root object, nor does it count all child objects.

If you want to count rows, choose an appropriate observation point, such as a JDBC wrapper mechanism or controlled profiling tooling. Do not add an extra traversal of `ResultSet` to count rows and expect MyBatis to still read it intact as before.

### Mapping Cost Sources That Commonly Need Verification

- A `resultMap` with multiple nested associations/collections.
- A JOIN producing a large number of intermediate rows.
- A TypeHandler parsing JSON, dates/times, or custom formats for every row.
- Constructors/setters performing significant extra logic.
- DTOs containing columns unnecessary for the use case.
- Creating many temporary objects when converting to the response DTO.

Do not conclude that reflection is the bottleneck merely because the application uses MyBatis. Conclusions must be based on profiles and data with realistic shape.

## 7. A Minimal Interceptor to Measure the Executor Boundary

The following example measures four-argument `Executor.query` calls and `Executor.update` calls. It is suitable as a basic observation layer for standard materializing queries; it does not replace JDBC tracing or a mapping profiler.

```java
import java.util.Properties;
import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;
import org.apache.ibatis.session.RowBounds;

@Intercepts({
    @Signature(
        type = Executor.class,
        method = "query",
        args = {
            MappedStatement.class, Object.class,
            RowBounds.class, ResultHandler.class
        }
    ),
    @Signature(
        type = Executor.class,
        method = "update",
        args = {MappedStatement.class, Object.class}
    )
})
public final class ExecutorTimingInterceptor implements Interceptor {
    public interface TimingSink {
        // Implementation needs to be lightweight, thread-safe, and non-throwing.
        void record(String statementId, long elapsedNanos, boolean success);
    }

    private final TimingSink sink;

    public ExecutorTimingInterceptor(TimingSink sink) {
        this.sink = sink;
    }

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement statement =
            (MappedStatement) invocation.getArgs()[0];
        long started = System.nanoTime();
        boolean success = false;
        try {
            Object result = invocation.proceed();
            success = true;
            return result;
        } finally {
            sink.record(
                statement.getId(),
                System.nanoTime() - started,
                success
            );
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // No properties needed in this example.
    }
}
```

Register an instance according to the application's configuration mechanism, such as adding the interceptor to `Configuration` when manually building the factory or using the corresponding Spring Boot plugin registration mechanism. Because the example has a constructor taking `TimingSink`, do not assume you can declare the class name in XML and have MyBatis instantiate that dependency automatically.

Limitations that must be documented when using the measurements:

- The interval may include results served from cache, not only SQL executed on the database.
- The sample does not separately intercept the six-argument `query` overload, `queryCursor`, or batch flushes.
- Internal calls on the same object do not necessarily pass through the plugin proxy; do not treat this as a complete counter for all nested queries.
- Plugin ordering and other plugins can change how much work is included within the measured interval.
- `success` only means the intercepted call returned normally; it does not prove the transaction committed.

If extended to intercept multiple overloads or multiple layers, a correlation mechanism is needed to avoid double-counting. Especially with batching, the time spent calling `update` may mostly be queuing work into the batch, while actual execution occurs during flush or commit.

`System.nanoTime()` is suitable for measuring elapsed time within the JVM. Do not use its absolute value to compare clocks across two machines.

## 8. Cursors Must Measure the Entire Consumption Process

A method returning `Cursor` typically finishes before all rows are read. A timer around the mapper call can be very small even if iteration takes many seconds.

Measure separately:

```text
Open query/cursor
  -> time to first row
  -> entire iteration process
  -> close cursor
```

During the iteration interval, distinguish application per-row processing from MyBatis/driver row delivery if deeper investigation is needed. Do not time a loop that performs network sends or file writes and attribute all of that duration to mapping.

Also record the number of rows processed and any early termination cases. A cursor that reads only 10 rows and stops cannot be directly compared with a list that reads 100,000 rows to conclude which strategy is faster.

The session/transaction scope must span the iteration. A test that causes the cursor to close prematurely is a lifecycle bug, not a valid performance measurement.

## 9. Lazy Loading and Serialization Can Create Costs Outside the Service

For example, a service returns a list with lazy associations. The service timer ends after 30 ms, but the serializer calls getters and triggers 20 more queries, making the HTTP call take 300 ms.

If you only measure the service, the slow part disappears from data-access reports. You must link those queries to the same trace and keep the request span open until the appropriate response boundary.

Some frameworks distinguish time until the response begins sending, until the controller returns, and until the body finishes sending. Choose a clear definition and use the same definition when comparing.

To determine the impact of lazy loading:

1. Observe when SQL is emitted relative to when the service returns.
2. Count repeated statements within the same request.
3. Check which getter or serializer triggers loading.
4. Try having the mapper return a DTO containing only the necessary data, then re-measure under the same workload.

Succeeding without exceptions does not prove lazy loading still ran within the original transaction. You must also check data consistency when changing loading strategies for optimization.

## 10. Observe the Connection Pool and the Database Together

A request may spend 80 ms waiting for a connection and only 5 ms running SQL. Shaving 1 ms off the SQL query does not solve the main wait time.

Monitor simultaneously:

- Connection acquisition time.
- Number of active, idle, and pending connections.
- How long transactions hold connections.
- Timeouts and connection acquisition errors.
- CPU, I/O, locks/waits, and running queries on the database.

Do not immediately increase pool size when seeing high pending counts. A larger pool can overload the database and slow down every query. Check for transactions holding connections too long, slow external tasks inside transactions, and server processing limits.

For slow SQL, use execution plans and server-side observation with representative parameters. Times in an administration tool can differ from the application due to cached data, plans, fetching, network, session settings, or how much of the result the tool actually reads.

## 11. Design Before-and-After Comparisons

A useful comparison must keep key conditions equivalent:

| Factor | Must Control |
| --- | --- |
| Data | Scale, distribution, selectivity, and relationships |
| Inputs | Small/large pages, common filters, and heavy cases |
| Load | Concurrency level and arrival rate of requests |
| Environment | JVM, driver, database, pool configuration, and machine resources |
| Cache state | State clearly whether cold or warm at the layers under consideration |
| Measurement | Same timer boundaries and same percentile calculation |
| Correctness | Results, ordering, pagination, and transactions remain correct |

JVM warm-up and cache state can significantly alter early measurements. Do not compare one run right after a restart against one that has already run many times and attribute all the difference to a mapper change.

Measure multiple runs and report distributions such as p50 and p95/p99 alongside throughput, error rate, and sample size. A low average can hide a group of very slow requests; percentiles from too few samples are also unreliable.

Do not sum the p95 of individual statements to deduce the request p95. Those percentiles can come from different requests. To explain a slow request, inspect its specific trace; to describe a distribution, compute it over the corresponding sample set.

If an optimization allows the system to handle more requests, check both latency at the same load and the new capacity limit. Comparing two runs with different loads without stating it clearly easily leads to misinterpretation.

## 12. Example of an Evidence-Based Conclusion

Suppose an illustrative report for a list API has these observations:

```text
- Request p95 is high as page size increases.
- Statement count does not increase with item count.
- Connection wait is low under the tested load.
- JOIN row count grows rapidly with the number of child relations.
- ResultSet handling and allocations increase accordingly.
```

A reasonable hypothesis is that intermediate data volume and object graph construction are contributing significantly. There is not yet enough basis to say the pool needs to be enlarged or caching needs to be enabled.

An experiment could be separating the paginated root query from a batched child query by IDs, or returning a leaner DTO. After the change, re-measure:

- Did round trips increase within an acceptable range?
- Did total row count and data transferred decrease?
- Did CPU/allocations and ResultSet handling time decrease?
- Did overall request p95 improve at the same load?
- Do results and consistency still satisfy the contract?

This is a cycle of hypothesis and verification. There is no single JOIN, nested select, cache, or cursor strategy that is optimal for every data shape.

## 13. Keep Observation Overhead Reasonable

Do not enable SQL and full parameter logging for every production request just to get more information. Synchronous logging, formatting large strings, and exporting data can themselves skew measurement results.

Use aggregated metrics for trends, sampled traces for execution paths, and a profiler under controlled conditions for CPU/allocations. When detailed logging is needed, limit scope and duration, and follow the system's data policies.

Tags should have bounded cardinality, such as statement ID, operation type, and success/failure outcome. Do not use user ID, SQL with substituted literals, or arbitrary parameter sets as metric tags because cardinality can grow very large.

Measurement mechanisms must not swallow original exceptions, alter transactions, or retain references to entire result sets longer than necessary. With an interceptor, the sink must be lightweight, thread-safe, and handle observation errors separately so it does not break the business path.

## 14. Practical Checklist

1. Choose one use case and clearly define the request duration to measure.
2. Attach correlation IDs across service, mapper, JDBC, and related activities.
3. Measure statement count, connection wait time, and data-access intervals first.
4. Observe row/column volume, repeated queries, and unexpected lazy loading.
5. If needed, measure ResultSet handling and profile CPU/allocations to isolate mapping hypotheses.
6. Check for nested timers, cursors, batching, and caching before interpreting numbers.
7. Make one targeted change and compare under the same conditions.
8. Verify end-to-end request latency, throughput, errors, and data correctness.

MyBatis performance measurement is useful when it connects SQL to the entire request. Database time, data transferred, and mapping work must be observed together; only then do you know whether to fix the query, reduce data, change the mapping, or adjust resource usage.