# Monitoring Memory When Building Large Object Graphs

A MyBatis query returning 1,000 parent objects can create tens of thousands of child objects, collections, strings, mapping keys, and JDBC buffers. If the data is serialized into JSON or retained in a cache, memory stays occupied even after the SQL finishes running.

Therefore, looking only at `List<OrderView>` element count is insufficient to evaluate memory. You must observe JDBC row count, Java graph shape, allocation rate, and reference chains keeping objects alive.

This lesson explains how to measure memory when MyBatis builds large graphs, locate the layer holding data, and bound memory using projections, pagination, batch loading, or sequential processing.

## 1. Memory Regions That Can Coexist Simultaneously

A data-reading flow typically passes through:

```text
Database
   |
   v
JDBC driver and result buffers
   |
   v
ResultSet + TypeHandler conversions
   |
   v
MyBatis mapping state
   |
   v
DTO/domain object graph and collections
   |
   +--> local cache or other caches if present
   |
   v
Serializer / response buffers / processing queues
```

Layers can overlap in lifetime. Reducing memory in one layer does not guarantee lower peak memory if another layer still holds the entire dataset.

| Layer | Objects You May Encounter | Question to Answer |
| --- | --- | --- |
| JDBC | Driver buffers, byte/char arrays, value objects | Does the driver load everything or fetch in chunks? |
| Mapping | Row-identity keys, temporary maps, wrappers, proxies | Does state need to be kept for the entire result? |
| Result graph | DTOs, `ArrayList`s, strings, domain types | How many parents/children exist and which columns are truly needed? |
| Session/cache | Cache entries, result lists, lazy loaders | How long does the session live, and who holds the result? |
| Post-query | JSON, byte buffers, task queues | Is data copied or queued without bounds? |

If the application runs out of memory after the Mapper returns, the cause can still be the graph built by the Mapper and retained by another layer.

## 2. Count Rows and Objects Accurately

Suppose a page has:

```text
1,000 orders
20 items per order
5 payments per order
```

Joining both independent collections can make the database return:

```text
1,000 × 20 × 5 = 100,000 JOIN rows
```

The intended logical graph contains only about:

```text
1,000 order objects
20,000 item objects
5,000 payment objects
```

That figure of 26,000 excludes collections, strings, timestamp fields, wrappers, maps, and temporary objects created while processing 100,000 rows.

MyBatis can merge repeated rows into the right objects when identifiers and resultMaps are right. That does not eliminate the rows the driver must read or the temporary data allocated during merging.

### Why Row Count Alone Cannot Predict Bytes

An item with only an ID and quantity differs from an item carrying a long description, JSON, or binary data. Size also depends on the JVM, string representation, sharing, collection capacities, and real data.

Do not assume a single byte constant for all DTOs. Measure on representative data, including long strings and child counts heavily skewed from the average.

## 3. Distinguish High Allocation From High Retention

These two problems have different symptoms and fixes:

| Concept | Meaning | Common Symptoms |
| --- | --- | --- |
| Allocation rate | Bytes/objects created over a time interval | Frequent GC even when final live set is modest |
| Retained/live memory | Objects kept reachable via live reference paths | Heap after GC cycles remains high or grows with completed work |
| Peak memory | Maximum memory when multiple layers run concurrently | OOM during serialization or concurrent requests |
| Committed heap | Memory the JVM has reserved for heap | Does not mean the entire region holds live objects |
| Process RSS | Resident memory of the whole process | Includes components outside the Java heap |

A large JOIN may create many temporary objects that get reclaimed, causing GC pressure. A cache retaining large result lists may have modest allocation rates yet sustain a large live set.

Heap rising during a query and dropping after work finishes does not prove a memory leak. Conversely, seeing a low current heap does not rule out an excessive memory spike when multiple requests run concurrently.

RSS higher than heap can involve direct/native buffers, thread stacks, metaspace, or other JVM internals. If Java heap does not explain process memory, expand measurements instead of guessing at resultMap tweaks.

## 4. Design a Comparable Measurement

Pick one specific flow, such as loading an order page and serializing the response. Hold constant:

- Input data and tenant.
- Parent count, child count distribution, and column sizes.
- JVM, heap limits, and GC configuration.
- Driver, database, and fetch settings.
- Cache hit/miss state and session lifecycle.
- Concurrent request count.
- Measurement scope, with or without serialization.

Mark at least these stages:

```text
A: before query
B: reading/mapping results
C: Mapper returns
D: serialization or result processing finishes
E: job and session ended, observed across GC cycles
```

Measuring only at point C easily misses peaks at D when both the result graph and JSON buffers exist together. Measuring only post-GC misses allocation rate during stage B.

Do not call `System.gc()` repeatedly in business flows to make numbers look cleaner. If using a test-environment procedure with forced GC, document that condition explicitly and do not treat it as normal production behavior.

## 5. Use JVM Tools Per Question

### 5.1. Metrics and GC Logs Reveal Trends

Track used heap, old generation if the collector exposes that concept, allocation/GC rates, pauses, request latency, and in-flight work. Correlate these with the statement ID or trace of the flow under analysis.

A sawtooth heap chart is not by itself an error. What matters is whether the post-GC baseline climbs across completed jobs, whether peaks approach the limit, and whether pauses affect latency.

If using GC logs, choose syntax and detail levels matching the project's JDK/collector. Do not change the collector at the same time as changing mappings and credit one specific change for the improvement.

### 5.2. JFR Helps Locate Allocation Sites

On JDKs with Java Flight Recorder, you can record a representative window. PowerShell example, substituting the process ID of the target JVM:

```powershell
$javaProcessId = 12345
jcmd $javaProcessId GC.heap_info
jcmd $javaProcessId JFR.start name=mybatis-memory settings=profile duration=60s filename=mybatis-memory.jfr
```

Inspect allocation samples/call stacks and GC events in an appropriate analysis tool. JFR helps spot where DTOs, strings, arrays, or maps are heavily allocated; sampled data is not an exact count of every byte allocated.

Call stacks pointing to a TypeHandler can indicate JSON parsing or type conversions creating many objects. Call stacks pointing to a serializer can prove the peak occurred after the query phase.

### 5.3. Class Histograms Show Which Classes Occupy Space

For example:

```powershell
jcmd $javaProcessId GC.class_histogram
```

Heap diagnostic commands can trigger safepoints, GC, or significant overhead depending on the command and JVM. Run them within an appropriate diagnostic window; do not poll them at high frequency like a lightweight metrics endpoint.

Histograms show instance counts and shallow sizes by class. They do not show who holds a specific instance or the retained size of the full graph behind it.

Classes worth watching include DTOs, `String`, byte/char arrays, `ArrayList`, map nodes, `CacheKey`, and driver classes. Many `HashMap` instances do not prove MyBatis caching is broken; follow reference paths to identify which layer owns those maps.

### 5.4. Heap Dumps Reveal Object Retention Paths

When investigating retention, capture a heap dump at a representative moment. Example using a prepared diagnostic directory with sufficient free space:

```powershell
jcmd $javaProcessId GC.heap_dump 'C:\diagnostics\mybatis-memory.hprof'
```

Heap dumps can be large, cause pauses or GC, and contain sensitive data from application memory. Handle files under project access and retention rules.

In your analysis tool, prioritize:

1. Dominator tree to locate objects retaining most memory.
2. Retained size rather than shallow size alone.
3. Paths to GC roots to see which lifecycle holds the graph.
4. Comparing snapshots after equivalent work finishes.

## 6. Read Reference Paths to Find the True Owner

Common retention paths look like the following; exact internal class names can vary by version:

```text
Request/service variable
  -> List<OrderView>
     -> OrderView
        -> List<OrderItemView>
```

```text
SqlSession / Executor
  -> local cache
     -> query result
        -> object graph
```

```text
Namespace cache or application cache
  -> cache entry
     -> large result list
```

```text
Executor queue
  -> task/lambda
     -> unprocessed page or result list
```

```text
Response buffering
  -> byte arrays/JSON representation
```

An `ArrayList` with a small shallow size can still retain a large object array and all element objects. Retained size shows the effect of releasing that reference.

If the root is an active request variable, it may be a necessary working set that is simply too big. If the root is a cache or long-lived queue, inspect size limits and eviction policies. If the root is a thread-local or unclosed session, investigate resource release.

Do not conclude “MyBatis leak” solely because a MyBatis class appears in a reference path. Determine why that owner stayed alive longer than expected.

## 7. MyBatis Behaviors That Affect Memory

### 7.1. `selectList` Builds a Full List

For Mapper methods returning `List<T>`, results are typically accumulated into a list before returning. Lowering `fetchSize` does not turn that list into something keeping only a small slice in heap.

Even if the driver fetches rows in chunks, the Java graph inside the list grows until the entire result set is processed.

### 7.2. Local Cache Retains References Within Session Scope

By default, session-scoped local cache can retain results for reuse. A long-lived session running multiple large queries can hold larger graphs than expected.

Updates, transaction completion, clearing cache, or closing the session affect local cache lifecycle per MyBatis mechanics. Observe the application's actual path rather than assuming a session ends right after every Mapper call in every environment.

`localCacheScope=STATEMENT` can reduce retention across statements, yet it does not free lists still referenced by application code, nor eliminate internal state needed while mapping one query.

`SqlSession.clearCache()` only clears references in that session's local cache. It does not remove data from a Java variable, response buffer, or application cache holding the same result.

### 7.3. `useCache=false` Does Not Disable Every Cache

On a select, `useCache=false` governs the statement's use of second-level cache per MyBatis mechanics. Do not treat it as a switch clearing local cache, JDBC buffers, or application result lists.

A namespace cache with a bounded entry count can still retain very large entries. Cache size attributes usually do not cap total bytes across the full result graph.

If caching stores large, rarely reused responses, measure hit rate, retained size, and associated copy/serialization costs before keeping that configuration.

### 7.4. Lazy Loading Does Not Guarantee Low Memory

Lazy loading avoids creating unused collections initially, yet proxies/loaders carry their own state. When a serializer or business logic reads every collection, the full graph can still materialize alongside extra queries.

Track both query count and when collections load. Do not measure memory right before getters trigger lazy loading and treat that as the entire request's peak.

### 7.5. Value Types and TypeHandlers Can Increase Allocations

Handlers that parse JSON into large object trees, copy byte arrays, or convert strings repeatedly can account for significant allocations. Optimize only after call stacks and measurements confirm them as hotspots.

Do not replace every domain type with `String` just to cut object counts without weighing the application contract. You can narrow columns/projections or avoid parsing unused fields before changing type design.

## 8. How Does `resultOrdered` Help Nested Result Maps?

When a JOIN produces multiple rows per parent, MyBatis maintains identity state to merge rows into the same object. If results are grouped properly by parent, MyBatis can release state for completed groups.

```xml
<select id="scanOrdersWithItems"
        resultMap="orderWithItemsMap"
        resultOrdered="true">
  SELECT ...
  FROM orders o
  LEFT JOIN order_item i ON i.order_id = o.id AND i.tenant_id = o.tenant_id
  WHERE o.tenant_id = #{tenantId}
  ORDER BY o.id, i.id
</select>
```

`resultOrdered="true"` is a promise that once rows advance to a new parent, rows of an earlier parent will never reappear later. It does not automatically add `ORDER BY` to the SQL.

If rows arrive interleaved as parent A, B, then A again, this declaration can corrupt result assembly. With composite keys or multiple nesting levels, ensure grouping order matches identifiers and actual mappings.

Crucially, `resultOrdered` can reduce retained mapping state, yet if the return value is still a `List` of all parents, that list still holds the entire completed graph.

With a Cursor or custom `ResultHandler` using nested collections, results must be grouped and configured per MyBatis requirements to emit completed parents. Never disable safety checks just to silence an error without proving rows are properly grouped.

## 9. Cursors for Sequential Processing: Preserve Both Lifecycle and Data Bounds

### 9.1. Mapper Returning Cursor

For exports that do not need nested collections, prefer a flat projection:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface OrderExportMapper {
    Cursor<OrderExportRow> scanRows(
        @Param("tenantId") long tenantId
    );
}
```

```xml
<select id="scanRows"
        resultType="com.example.order.OrderExportRow"
        fetchSize="500"
        resultSetType="FORWARD_ONLY">
  SELECT id, code, created_at
  FROM orders
  WHERE tenant_id = #{tenantId}
  ORDER BY id
</select>
```

The example assumes `OrderExportRow` has matching properties and the project configures mapping `created_at` to `createdAt`, or uses an explicit resultMap/alias.

`fetchSize=500` is illustrative. It is a JDBC hint with driver-specific support conditions, not a guarantee bounding heap to 500 objects.

With PostgreSQL JDBC, cursor-based result fetching typically requires a positive fetch size and auto-commit disabled on the connection, along with matching query/driver conditions. Other drivers have different mechanisms and options; verify with actual memory and behavior measurements.

### 9.2. Consuming a Cursor Inside an Active Transaction

```java
@FunctionalInterface
public interface RowSink<T> {
    void write(T row) throws java.io.IOException;
}
```

```java
@Transactional(
    transactionManager = "ordersTransactionManager",
    readOnly = true
)
public long export(long tenantId, RowSink<OrderExportRow> sink)
        throws java.io.IOException {
    long count = 0;
    try (Cursor<OrderExportRow> cursor = mapper.scanRows(tenantId)) {
        for (OrderExportRow row : cursor) {
            sink.write(row);
            count++;
        }
    }
    return count;
}
```

The method belongs to a Spring-managed service invoked across a valid transaction boundary. `mapper` is bound to the datasource of the matching manager.

In MyBatis Spring, returning a Cursor outside and iterating after the session/transaction ends can hit an already-closed cursor. Keep iteration inside the active resource lifecycle. Returning a callback or streaming response is still insufficient if the callback only runs after the transaction-opening method has returned.

The sink must write and release rows progressively. If `sink.write` just appends into another list, you have only moved where the whole result is retained rather than bounding memory.

Do not share the same Cursor or SqlSession across threads. If pushing rows into a processing queue, the queue must be bounded with backpressure; a producer faster than the consumer can grow heap even if reading uses a Cursor.

### 9.3. A Cursor Does Not Make One Huge Root Object Small

A single root with hundreds of thousands of children still needs substantial memory if returned as one complete graph. A root-level Cursor only allows releasing memory between roots; it does not split a collection inside one root.

For exports, flat rows are usually preferable. For APIs, consider collection pagination or a dedicated endpoint rather than always materializing the entire graph.

## 10. Keyset Batching to Control Working Set

When you prefer not to hold a connection/cursor open long, fetch batches of roots using bounded SQL:

```xml
<select id="findNextPage" resultType="com.example.order.OrderRow">
  SELECT id, code, created_at
  FROM orders
  WHERE tenant_id = #{tenantId}
    AND id &gt; #{lastId}
    AND id &lt;= #{upperId}
  ORDER BY id
  LIMIT #{pageSize}
</select>
```

After each batch:

1. Fetch required children using a bounded key set.
2. Process or write out the batch's results.
3. Update `lastId` from the last processed ID.
4. Do not retain finished pages in collections or pending tasks.
5. End session/transaction lifecycles per each batch's design.

`upperId` can be fixed at the start so the job does not chase newly inserted records with higher IDs. It does not establish a consistent snapshot across updates/deletes occurring during processing; consistency requirements must be designed separately.

Database-level SQL limits are clearer than assuming `RowBounds` always becomes physical pagination. Final SQL behavior still depends on plugins and configuration.

Bounding root count per batch also does not strictly bound child count or byte size. With skewed data, measure the largest batch, bound collections per business rules, or switch to flat projections.

## 11. Estimating Concurrency Impact

Suppose measurements show an average graph working set of about 32 KiB per root in a representative scenario. Loading 1,000 roots once takes roughly:

```text
1,000 × 32 KiB = 31.25 MiB
```

Eight concurrent requests can require around 250 MiB for those graphs alone, excluding JDBC, temporary objects, JSON, caches, and the rest of the application. These numbers only illustrate multiplying from hypothetical measurements, not a default MyBatis footprint.

Estimate peaks using:

```text
Concurrent tasks
× peak working set per task
+ shared data/caches
+ baseline application/JVM memory
```

An optimization that cuts latency and lets more large requests run concurrently can also alter peak memory. Measure throughput, concurrency, and memory together instead of inspecting single-request latency in isolation.

Raising `-Xmx` can create headroom for a valid working set, yet it does not substitute for bounding results or fixing unbounded retention. In containers, also leave room for off-heap memory and real process limits.

## 12. Sample Diagnostic Walkthrough

**Symptom:** exporting 200,000 orders spikes heap, causes heavy GC, and occasionally OOMs during file generation.

**Initial check:** Mapper returns `List<OrderGraph>`, where each graph has items and several JSON columns; the service then builds another list of strings before writing the file.

**Evidence to collect:**

- JDBC row count and parent/child object counts.
- Allocations during mapping, JSON parsing, and export string building.
- Retained paths from the result list and the string list.
- Memory peaks before and after file writing begins.

**Changes to evaluate:**

- SELECT only columns actually used in the export.
- Use a flat projection instead of building unnecessary graphs.
- Consume via a Cursor or bounded keyset batches.
- Stream writes incrementally without accumulating another string list.
- Keep concurrent export jobs within memory and pool capacity.

**Verification:** output file has no missing or duplicate rows, peak heap drops, post-job live set returns to a stable baseline, and total time/connection usage still meets requirements.

You do not need to apply every change at once. Pick changes targeting the layer holding memory, then re-measure on the same dataset to confirm real impact.

## 13. Criteria for Completing Memory Optimization

A change is only successful when data remains correct and memory evidence is sound:

- Measured across the full usage lifecycle, including lazy loading and serialization if present.
- No roots or children lost when changing reading/pagination approaches.
- Nulls, ordering, and resultMap identifiers remain accurate.
- The driver genuinely exhibits the expected fetch behavior.
- Sessions, cursors, statements, and queues have clear lifecycles.
- Caches do not unintentionally retain processed large graphs.
- Peak and live set are checked under representative concurrency.
- Latency, throughput, and connection hold time do not degrade beyond acceptable bounds.

The most important step is finding who is retaining data and until when that data is still needed. Once lifecycles and working sets are clear, projections, batch bounds, Cursors, or cache adjustments become verifiable changes.