# Distinguishing Abstraction Overhead from Store Query Cost

## 1. A Slow Repository Does Not Yet Tell You Which Layer Is Slow

An API call that invokes a repository and takes 500 ms does not mean Spring Data Commons spends 500 ms processing the abstraction. During that interval, the request may be waiting for a connection, the datastore may be scanning a large volume of data, a count query may be running, or the application may be loading additional relationships when serializing entities to JSON.

Conversely, the abstraction is not free either. Proxies, metadata, parameter conversion, object creation, projections, and mapping all consume CPU or memory. When store operations are very fast, result sets are large, or call frequency is high, the application-side overhead can become significant.

The goal of performance analysis is to determine **which layer owns each cost, how many times it is paid, and what can be reduced while preserving the same contract**. You should not start with the conclusion that "repositories are always slow" or "the database is always the bottleneck."

Spring Data Commons provides shared abstractions such as Repository, CRUD, derived queries, pagination, sorting, projections, and auditing. Query creators, mapping, drivers, and the actual datastore still belong to the respective modules and integration components. Sharing a common API does not mean different stores share the same execution plan or the same cost.

## 2. Map Out the Path of an Operation Before Measuring

A data read call may go through:

```text
Controller or application task
    -> service and transaction interceptor if present
    -> repository proxy
    -> implementation or query method selection
    -> module query creation/binding
    -> waiting for resources from the pool
    -> driver and data transfer
    -> datastore execution
    -> reading results, converting, and materializing objects
    -> business logic, projection, or DTO conversion
    -> response serialization
```

This is a generalized model. The exact order of opening a transaction, acquiring a connection, executing, and reading results depends on the module, provider, and API style. Some stages can also interleave or overlap, especially with streaming and reactive flows.

### Categorizing Costs by Responsibility

| Cost Category | Examples | Should Not Be Attributed Solely To |
| --- | --- | --- |
| Composition and dispatch | Repository proxy, fragment selection, interceptors | Datastore |
| Metadata and query preparation | Method parsing, mapping metadata, parameter binding | Server-side SQL or query execution time |
| Conversion and object creation | Converters, entities, DTOs, projections | Repository proxy alone |
| Resource waiting | Connection pool queue, threads, or concurrency limits | Method name parser |
| Driver and data transfer | Protocol, round trips, result decoding | Server processing time alone |
| Store execution | Scans, joins, sorts, locks, indexes, shard fan-out | Spring Data Commons |
| Induced work | Count queries, lazy loading, lookups in callbacks | A single content query |
| Post-repository processing | Data assembly, serialization, calling other services | The repository method that already returned |

Some work sits on the boundary between categories. What matters is setting consistent measurement boundaries and avoiding double counting. For instance, a timer around the driver may already include server time plus result transfer; do not add that entire timer again to server time to compute a total.

## 3. Initialization Cost Differs from Per-Call Cost

### 3.1. Work That Commonly Occurs When Creating a Repository

Depending on the module and configuration, repository discovery, metadata construction, derived query parsing, and query object creation may happen during startup or on first use.

Therefore, you should not assume that every call to `findByStatus()` re-parses the entire method name from scratch. Metadata or query structures can be reused, while parameter value binding and execution still happen per call.

Nor should you assume all of this cost has always been paid at startup. Lazy mechanisms, deferred initialization, or specialized query paths can shift part of it to the first call.

### 3.2. The First Call Is Also Affected by Many Other Factors

A first request can be slow because of:

- Class loading, JIT compilation, and initialization of Java components.
- Connection creation, authentication, or network setup.
- Initialization of providers, codecs, converters, or mapping metadata.
- Cold data caches, plan caches, or other caching layers.
- The datastore needing to read data pages not yet in memory.

If you take only the first call to compare a repository against a native query, the result will very easily reflect warm-up differences. Startup/first-call latency and steady-state latency should be reported separately.

Warm-up also does not mean ignoring production cold-start requirements. If the application frequently scales from zero or opens new connections, that cost remains a separate target that must be measured.

## 4. Number of Store Round Trips Usually Matters More Than Number of Java Calls

### 4.1. One Repository Method Can Trigger Multiple Store Operations

For example, an API returning `Page<Course>` may need a content query and a total count query. Afterward, reading relationships on each entity can trigger additional queries in certain mapping models.

```text
1 repository call in application code
    -> query to fetch the data page
    -> possibly a count query
    -> possibly additional queries when reading relationships
```

The number of repository calls is not the number of round trips. Conversely, an operation might not need to hit the store at all in cases where a cache or persistence context satisfies the request. You need to observe the actual execution path.

### 4.2. `Page`, `Slice`, and `List` Have Different Contracts

| Result Type | Main Information | Performance Implications to Watch |
| --- | --- | --- |
| `Page<T>` | Page content and total elements/pages metadata | May require a count query; in some cases the module can infer the total or optimize to avoid counting |
| `Slice<T>` | Data slice content and whether a next slice exists | Typically checks for extra data to determine if a next part exists; does not guarantee total element count |
| `List<T>` with supported limiting | List of fetched results | Does not automatically provide totals or next-page information |

Do not assert that every call returning `Page` always runs exactly two queries. Nor should you treat `Slice` as free: it still has to fetch data and may need an extra element depending on how the module implements it.

If the UI only needs a "Load more" button, `Slice` may fit the requirement better. If the business requirement strictly needs an exact total, dropping the count just to get prettier benchmarks is changing the contract, not an equivalent comparison.

### 4.3. N+1 Is a Change in Access Shape

In JPA, a list of entities with lazy relationships can trigger additional queries when accessing each relationship. The exact query count also depends on caches, fetch plans, batch fetching, and the number of distinct related objects.

This is an access cost arising from how mapping and data are used. It is not a fixed cost of a repository going through a proxy. Replacing the proxy while keeping the same relationship traversal pattern may fail to eliminate those round trips.

Do not apply JPA's persistence context or lazy relationship concepts verbatim to every module. With document stores or other APIs, assembling data in the application can also generate multiple calls, but the mechanism must be analyzed separately.

## 5. Same Method Structure Does Not Mean Same Query Cost

Consider these methods:

```java
List<Customer> findByTenantIdAndStatus(String tenantId, String status);

List<Customer> findByEmailContainingIgnoreCase(String text);

long countByTenantIdAndStatus(String tenantId, String status);
```

All three are derived queries, yet the store's work can differ greatly:

- Equality on an appropriate filter key can use an index efficiently.
- Case-insensitive substring matching may require expressions or a different search strategy, depending on the store and collation.
- Accurately counting a large set may still require processing many entries or records, even without returning entities.

The parser handling method names is not enough to explain these differences. You must inspect the actual query, parameters, data size, value distribution, and execution plan.

You should not claim that `ContainingIgnoreCase` always scans all data or can never use an index. A store may have collations, expression indexes, text/search indexes, or other primitives. What needs to be verified is whether the query generated by the module can leverage that mechanism under the desired semantics.

### Derived Queries and `@Query` Have No Fixed Speed Ranking

If a derived query and an explicitly declared query produce the same query, same parameters, same returned data, and same execution conditions, the store-side execution can be equivalent. Changing the declaration style does not automatically make a query faster.

A `@Query` may be faster because it selects fewer fields, adds predicates, uses a different join, or changes the access strategy. In that case, the improvement comes from the query shape or data volume, and cannot be attributed entirely to "removing the parser."

With custom fragments, you also need to identify what the fragment changes. Calling a template or driver directly can alter mapping, lifecycle, transactions, and semantics all at once; any measured difference is no longer an isolated measurement of repository proxy overhead.

## 6. Data Volume and Mapping Can Overshadow Dispatch

### 6.1. Returning Few Elements Does Not Guarantee Reading Little Data

A page of 20 entities can contain many large columns, wide documents with many fields, or additionally loaded relational data. You should observe all of the following:

- Number of rows/documents read by the store to find the results.
- Number of rows/documents returned.
- Bytes transferred over the network.
- Number of objects and amount of memory allocated.
- Final response serialization work.

A query returning 20 items after scanning millions of records can still be expensive. Conversely, a well-indexed query that returns a very large number of bytes may be bottlenecked by data transfer and materialization.

### 6.2. Projections Can Reduce Cost, but You Must Inspect the Generated Query

An example specific to a JPA repository with appropriate mapping:

```java
interface CourseListView {
    Long getId();
    String getTitle();
    Instant getCreatedAt();
}
```

```java
interface CourseRepository extends Repository<Course, Long> {

    Slice<CourseListView> findByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable
    );
}
```

```java
Pageable request = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);
```

These snippets omit imports and the `Course` mapping. The example illustrates the need to fetch only list fields without needing an exact total. Projection capabilities and select optimization must be verified for the specific module and query form.

Do not assume every projection causes the store to read only a few exact fields. Open projections, computed expressions, nested paths, or joins can impose different optimization limits. Even when a query selects only a few columns, the store may still read additional data for filtering and sorting.

If the response requires related data such as the instructor's name, that requirement must be designed properly into the query/projection. Dropping required fields from the response to reduce latency is not a behavior-preserving optimization.

### 6.3. Streaming and Reactive Do Not Erase Data Cost

`Stream<T>` can help process results incrementally, but resources must still be closed and the access scope kept appropriate. In JPA, the persistence context can also retain entities already read, so streaming does not automatically guarantee low memory usage.

`Flux<T>` or `Mono<T>` change the execution model and wait management. They do not automatically make an unindexed query run faster. You must measure subscription time, time to first element, full completion, and cancellation/resource release behavior as required.

If you only measure the time to construct a publisher without subscribing, the measurement does not reflect the query. Similarly, measuring the time to return a stream without consuming it can omit most of the result-reading work.

## 7. Query Plans and Indexes Belong to the Store, Not the Abstraction Name

Suppose an API filters by tenant and status, and sorts by timestamp and ID. For a relational database supporting the corresponding syntax, a candidate index could be illustrated as:

```sql
CREATE INDEX idx_course_tenant_status_created_id
ON course (tenant_id, status, created_at DESC, id DESC);
```

This is an example for analysis, not a formula to apply to every table or every store. Effectiveness depends on data distribution, selectivity, other predicates, sort order, and optimizer decisions. Indexes also increase storage and write costs.

Questions to answer when inspecting a plan:

1. Which index does the store use, or why did it choose a scan?
2. How many records/entries are read compared to the number returned?
3. Are there large sorts, spills, expensive joins, or fan-outs?
4. Is time spent mostly on CPU, I/O, lock waits, or resource waits?
5. Does the count query have a different plan from the content query?

An index supporting a filter does not automatically turn every exact count into a constant-time operation. Deep offset pagination can also still require skipping large amounts of data even with an index.

If you need to read a large set sequentially, keyset/cursor pagination or scrolling may be appropriate when supported by the module and query. It requires a stable ordering, delimiting keys, and a matching navigation contract; it does not directly replace every requirement to jump to an arbitrary page.

## 8. Write Costs Also Need to Be Decomposed

A `save()` call may include new-entity detection, conversion, callbacks, auditing, write operations, and waiting for transaction completion. In JPA, SQL may execute at flush or commit after the `save()` call depending on entity state and provider.

Therefore, a benchmark that wraps only the `save()` call can miss deferred write work. To measure a completed business unit of work, you need to identify transaction boundaries and store acknowledgment points.

### Do Not Infer Batching from `saveAll()`

`saveAll()` is an API for saving multiple objects. The abstraction contract does not guarantee that every module implements it as a single bulk operation or a single round trip.

Performance depends on:

- Whether entities are new or updates, and the state-detection mechanism.
- How the module/provider implements saving multiple objects.
- Batching configuration, batch size limits, and ID generation type.
- Transactions, write concern, or corresponding acknowledgment levels.
- Callbacks, auditing, and auxiliary queries in application logic.

For example, `AuditorAware` or callbacks can run extra queries if implemented that way. When saving many entities, those lookups can multiply. That slowdown is induced work on the write path; you cannot simply look at the number of `saveAll()` calls and conclude the driver is slow.

If switching to a bulk API for speed, you must re-check versioning, callbacks, audit fields, and error semantics. Bypassing a data protection mechanism to get lower numbers must be recognized as a behavior change.

## 9. Designing Measurements to Isolate Causes

### 9.1. Start from a Meaningful Workload

Before comparing, fix or record:

- Representative queries and parameter sets, covering both common cases and heavy cases.
- Data size, distribution, and indexes.
- Required returned results, ordering, limits, and consistency guarantees.
- Transactions, write acknowledgment levels, caches, and connection pools.
- Concurrency level, warm-up duration, and observation window.

A single request on a laptop does not describe behavior when many requests contend for a pool or the same record. Conversely, an overly high load test may primarily measure queuing because the system is already overloaded.

### 9.2. Measure Across Observation Layers

| Observation Layer | Useful Data |
| --- | --- |
| API or business unit | Latency, throughput, error rate, response size |
| Service/repository | Call counts, result types, transaction scope |
| Driver/pool | Actual operation count, pool wait time, connection hold time |
| Store | Query plan, records read, processing time, locks, and resources |
| JVM | CPU profile, allocation, GC, materialized object count |

Correlate observations across the same request or the same workload. Query logs can prove operation counts and query shapes, though full logging also carries overhead and may contain sensitive parameters. Choose a logging level sufficient for the measurement goal.

Average latency can hide slow requests. Look at percentiles such as p50, p95, and p99 when enough data is available, alongside throughput and error rate. Do not add component p95 values together to estimate end-to-end request p95; they do not necessarily belong to the same execution.

### 9.3. Measure Work That Actually Completed

For synchronous flows, decide whether the timer ends after the repository, after mapping, or after serialization. For streams/reactive flows, consume the same data volume used in production. For transactional writes, observe errors and timing at commit.

Some queries may only execute when accessing properties or flushing before another query. If the timer is placed in the wrong spot, cost shifted to a later step may be mistaken for eliminated cost.

## 10. Comparing Abstractions Against Lower-Level Access Fairly

You can compare multiple access paths, but you must explicitly record the differences:

| Comparison | What It Can Help Understand | What Must Not Be Concluded Immediately |
| --- | --- | --- |
| Repository vs. template using the same query/mapping | Overhead of some higher-level organizational layers | All differences are caused by the proxy |
| Full entity vs. DTO/projection | Data and materialization cost | Native queries are always faster than derived queries |
| Mock repository vs. plain Java implementation | In-memory call cost of the fixture | Production query cost |
| Direct driver vs. repository | Total difference between the two chosen access paths | This is an isolated measurement of Spring Data Commons |

A valid comparison must keep the query, parameters, returned data, transaction, and guarantee level equivalent. If the driver path skips conversion, auditing, or version checks, separate those differences before interpreting results.

Microbenchmarks can help measure in-memory dispatch or allocation when designed with an appropriate tool like JMH. They do not replace integration benchmarks for network and store costs. In microbenchmarks, JIT, dead-code elimination, and unrepresentative fixtures can make results misleading if relying only on manual loops and clocks.

Do not subtract two p95 numbers from two workloads and call the difference "proxy overhead." Noise, caches, query plans, and queuing can change between runs. You need multiple samples, clear comparison conditions, and profiling to support conclusions.

## 11. Using Cost Share to Prioritize Work

Suppose in a simple model, stages run sequentially and the abstraction accounts for only a fraction `f` of total time. If that part is sped up by a factor of `s`, the overall speedup is estimated by:

```text
Speedup = 1 / ((1 - f) + f / s)
```

If the abstraction accounts for 5%, even assuming it is completely eliminated, the maximum speedup in this model is only about `1 / 0.95`, or roughly 1.053x. This is a mathematical example, not a pre-measured ratio for Spring Data.

Conversely, if mapping and allocation dominate CPU when returning large datasets, optimizing projections or reducing object counts can make a clear difference. There is no fixed ratio applicable to every application.

In systems with queues or resource utilization near saturation, the relationship is no longer simply linear. Reducing some CPU or connection hold time can reduce queuing for many requests. Therefore, re-verify under realistic workloads after making changes.

## 12. Analyzing a Course List API

### Current State

The API only displays ID, title, and creation time, yet it currently:

1. Fetches `Page<Course>` with full entities.
2. Counts totals even though the UI only has a "Load more" button.
3. Lets serialization access additional related data.
4. Filters by tenant and status then sorts on a large dataset without verifying an appropriate index.

A report saying "a repository call is slow" fails to pinpoint which of these four points consumes the time.

### How to Analyze

- Count store operations per request, separating the content query, count query, and additional queries.
- Inspect the query plan, amount of data read, and sort time of the content query.
- Measure returned bytes, allocations, and serialization time.
- Monitor pool wait times as concurrency increases.
- Confirm whether the UI contract truly requires the total element count.

### Changes to Consider Based on Evidence

If totals are not needed, choose an appropriate `Slice`. If only three fields are needed, use a corresponding projection/query. If serialization causes unintended extra queries, shape the required data into an explicit response within the appropriate scope. If the query plan shows expensive scans/sorts, evaluate indexes or query shape.

After each change, keep verifying results, tenant isolation, ordering, and limits. If multiple changes are applied at once, the final result may look good, but it becomes hard to attribute the impact to individual causes.

If after these steps most CPU still lies in mapping/conversion, only then do you have evidence for deeper application-side optimization. There is no need to abandon repositories simply because the initial API returned too much data.

## 13. Conclusions Easy to Get Wrong

| Conclusion | Flaw in Reasoning |
| --- | --- |
| "Long method name means slow query" | Name length does not describe records read or round trips |
| "One method equals one query" | Counts, lazy loading, callbacks, and flushes can trigger extra operations |
| "Returning few items means the store processes little data" | Filtering/sorting may read far more than what is returned |
| "With an index, counts and deep offsets are cheap" | Still need to check entries processed and the query plan |
| "Projections always read only the declared fields" | Optimization depends on projection type and module |
| "Reactive makes the database faster" | The waiting model changes; store work still has to execute |
| "`saveAll` is definitely a single bulk write" | The CRUD contract does not guarantee the same strategy across all modules |
| "Native is faster, so the proxy caused the whole difference" | The query, mapping, or transaction may have changed |
| "Measuring around `save` measures commit" | Some write paths defer work until flush/commit |

## 14. Applied Exercise

An API takes a long time even though it only returns 30 customers. The development team proposes replacing all derived queries with direct driver queries. Initial observations show the method returns `Page`, the response accesses related relationships, and some requests wait on the connection pool.

Build an analysis plan:

1. Categorize potential costs across abstraction, mapping, queuing, and store.
2. Identify timer boundaries and operations to observe so lazy loading or counts are not missed.
3. Establish fair comparison conditions between the repository and driver path.
4. Propose one small, verifiable change based on actual response requirements.
5. State the guarantees that must be preserved, including tenant isolation, ordering, total count if required, and transactions.

A good solution should identify what evidence could refute the hypothesis that "the proxy is the main cause," while still allowing the conclusion that application-side cost is worth optimizing if profiling actually shows it.

## 15. Key Takeaways

Abstraction cost is one part of the data access path, not identical to the total time of a repository method. Operation counts, query shape, data read/returned, mapping, and resource waits usually need to be observed separately.

Effective optimization starts from a workload with a clear contract, measures the work that actually completed, and selects changes based on actual cost shares. Shared Spring Data APIs help organize access; final guarantees and performance still depend on the module and datastore in use.
