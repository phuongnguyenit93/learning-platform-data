# Reducing Repeated Queries, Limiting Results, and Avoiding Unnecessary Full Scans

The performance of a Spring Data KeyValue application depends on how many times it accesses the data store, how many values each query inspects, how many objects are allocated in the JVM, and how long those objects stay on the heap. With the Map adapter, data resides in process memory so reads can be fast, yet a large keyspace still consumes heap and a filtering/sorting query may have to inspect many entries.

Performance optimization starts with reading only the data you need. Avoid calling repositories in loops, avoid loading the entire keyspace and filtering in the service, use ID-based operations when IDs are known, limit result counts, and choose `count`/`exists` when entities are not needed. At the same time, understand the adapter's limits: a small result page does not necessarily mean the backend read only that page's entries.

## Viewing Cost Along the Data Path

A query typically travels through a repository or `KeyValueOperations`, `KeyValueTemplate`, the query engine, and the adapter. Cost can accrue at every step:

~~~mermaid
flowchart TD
    A["Service"] --> B["Repository / KeyValueOperations"]
    B --> C["KeyValueTemplate"]
    C --> D["QueryEngine"]
    D --> E["KeyValueAdapter"]
    E --> F["Keyspace / Map"]
    F --> G["Read and map values"]
    G --> H["Filter, sort, limit results"]
    H --> I["Return entities to Service"]
~~~

Key factors:

| Factor | Potential Cost |
|---|---|
| Call count | Round trips, lookups, mapping, and repeated API call overhead |
| Keyspace size | Number of entries iterated when the query engine filters in memory |
| Predicate | Number of condition evaluations and property access cost |
| Sort | Number of comparisons and temporary memory for sorting |
| Results | Number of entities and object graphs retained simultaneously |
| Mapping | Value conversion, creating collections or nested objects |
| Lifecycle | Heap held for long periods, increasing garbage collection pressure |

No single optimization fits every adapter. Measure the actual query path, identify what consumes the most time or heap, and only then make changes.

## Avoiding Repeated Queries in Loops

A common pattern that causes excessive store accesses is calling `findById` for each ID:

~~~java
for (String id : productIds) {
    productRepository.findById(id).ifPresent(this::process);
}
~~~

With `n` IDs, this code calls the repository `n` times. Each call may repeat metadata lookup, keyspace resolution, adapter access, and result mapping.

If the repository supports `findAllById`, pass the ID collection in a single call:

~~~java
Iterable<Product> products = productRepository.findAllById(productIds);

for (Product product : products) {
    process(product);
}
~~~

This expresses multi-ID retrieval more clearly and avoids repository call loops from the service. However, the `findAllById` API does not guarantee that every adapter executes a native batch request or returns results in the exact order of the input ID list. If input ordering must be preserved, index results by ID and reconstruct the list in the desired order.

If the ID list is very large, split it into bounded batches to avoid holding a huge number of entities on the heap at once. Batch sizes should be measured on real data rather than picked arbitrarily as a magic number.

## Using the Right Operation for the Need

The service does not always need to load entities:

| Need | Appropriate API | Benefit |
|---|---|---|
| ID known, need one entity | `findById(id)` | Direct access by key |
| Need multiple entities by known IDs | `findAllById(ids)` | Avoids per-ID calls in a loop |
| Only need to know if a record exists | `existsById(id)` or `exists(query, type)` | Avoids materializing full results into a list |
| Need a count | `count()` or `count(query, type)` | Avoids loading entities just to count them |
| Need a filtered subset | `find(query, type)` with result limits | Bounds the number of returned entities |
| Need to update one entity | Read by ID then write that entity | Avoids scanning the whole keyspace when key is known |

For example, if you only need to confirm whether a product exists:

~~~java
boolean exists = productRepository.existsById(productId);
~~~

If you need to count active products:

~~~java
import java.util.function.Predicate;

import org.springframework.data.keyvalue.core.query.KeyValueQuery;

Predicate<Product> active = Product::isActive;
KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(active);

long activeCount = operations.count(query, Product.class);
~~~

With the Map adapter and the `Predicate` query engine, `count` or `exists` may still inspect many values in the keyspace. These APIs avoid creating and holding an entity list in the service, but they do not mean the backend can answer instantaneously via an index. Distinguish reducing returned data from reducing how many entries the backend reads.

## Do Not Call findAll and Filter in the Service

The following pattern often allocates many objects and holds all results in memory:

~~~java
List<Product> affordable = StreamSupport
        .stream(productRepository.findAll().spliterator(), false)
        .filter(product -> product.getPrice() != null)
        .filter(product -> product.getPrice().compareTo(limit) <= 0)
        .toList();
~~~

If you only need a subset of products, push the condition into the query:

~~~java
import java.util.function.Predicate;

import org.springframework.data.keyvalue.core.query.KeyValueQuery;

Predicate<Product> criteria = product ->
        product.getPrice() != null
        && product.getPrice().compareTo(limit) <= 0;

KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(criteria);
Iterable<Product> affordable =
        operations.find(query, Product.class);
~~~

The query engine can filter directly in the query layer instead of having the service load and hold the entire list. With the Map adapter, that does not guarantee only matching entries are read from the Map: the query engine may still iterate over keyspace values to evaluate the `Predicate`. The clearest benefit is avoiding materializing full results in the service and centralizing filter logic in the query layer.

With backends supporting native queries, the same `KeyValueQuery` can be translated by the adapter/query engine into a server-side query and leverage indexes. This capability depends on the implementation; do not infer from the common API that every backend executes the same way.

## Limiting Results with KeyValueQuery

`KeyValueQuery` carries criteria along with offset and row count limits. For example:

~~~java
import java.util.function.Predicate;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

Predicate<Product> active = Product::isActive;

KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(active);
query.setSort(Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
));
query.setOffset(0);
query.setRows(25);

Iterable<Product> firstPage = operations.find(query, Product.class);
~~~

Here the query requests at most 25 active products, sorted by creation time descending and ID ascending. ID serves as a secondary criterion to distinguish products with identical creation timestamps.

The `offset` and `rows` properties are set on `KeyValueQuery`; verify the exact signatures for the Spring Data KeyValue version your application uses. The query engine must apply filtering and sorting before applying offset and row limits. Limiting before sorting would produce a page that does not reflect the order of the full dataset.

### Limiting Results Does Not Mean Limiting Read Work

With the Map adapter, the query engine may have to:

1. Retrieve values from the keyspace.
2. Evaluate the `Predicate` on those values.
3. Sort matching values if the query specifies a `Sort`.
4. Apply `offset` and `rows`.
5. Return the slice falling within the page.

Therefore, `rows = 25` limits the number of returned entities, yet the engine may still examine thousands or millions of entries beforehand. If sorting is present, sort cost may also depend on all matching elements, not just the final 25 elements.

With backends supporting native limits and sorting, the adapter can push offset/limit down to the backend to reduce transferred data. Inspect the implementation or measure the query to see which layer enforces the limit.

## Choosing Sensible Offsets and Page Sizes

Offset pagination suits moderate datasets and simple UI requirements. When data changes between calls, records can shift across pages. Sorting by a total order with ID as a tie-breaker keeps results more consistent when the dataset is static:

~~~java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
);
~~~

Do not pick an excessively large page size just to cut down on call count. A large page increases the number of objects held simultaneously, serialization cost, and client-side processing time. Too small a page increases call count and overhead. Measure response times, heap, and request counts to choose a reasonable limit.

For continuously changing data or deep offsets, consider cursor/keyset pagination if the backend supports it. A cursor should be based on the last sort values, such as `(createdAt, id)`, rather than just an offset. A custom query engine must implement the corresponding cursor criteria and sort; `KeyValueQuery` does not automatically provide a consistent snapshot across multiple requests.

## Reducing Sorting and Mapping Costs

Sorting by multiple attributes or nested property paths can incur significant property-access and comparison costs:

~~~java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.asc("category.name"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);
~~~

Ways to reduce costs:

- Sort only when the UI or business logic actually needs that ordering.
- Keep the number of sort criteria to what is strictly necessary.
- Use simple, stable properties whenever possible.
- Include ID as a tie-breaker instead of relying on Map iteration order.
- Avoid repeated string conversions or expensive computations inside comparators.
- If the backend supports native sorting and indexes, consider pushing sorting down to the backend.

If the service only needs a few fields for display, avoid holding multiple copies of large entity graphs. Convert each element to a DTO while iterating results and release entity references once no longer needed. With the Map adapter, entities remain in the Map; DTO conversion only reduces extra objects held by the request and does not free the original data from the keyspace.

## Managing Heap When Using the Map Adapter

The Map adapter retains data in process memory. The heap contains not only entity objects, but also:

- Maps and internal entry structures.
- Keys, values, and references between them.
- Domain strings, collections, and nested objects.
- Query results, temporary lists, DTOs, and serialized data.
- Caches or references retained by services.

Entry count alone is insufficient for accurately estimating heap usage. Two keyspaces with the same entry count but different object graphs, strings, and collections can occupy vastly different amounts of memory.

Recommended practices:

1. Cap the amount of data the application loads into the Map.
2. Avoid keeping multiple concurrent copies of the same entity set.
3. Process in batches when input or output data is large.
4. Clear references to temporary collections after processing finishes; do not keep them in singleton services unnecessarily.
5. Design clear lifecycles and cleanup for temporary data.
6. Monitor heap, allocation rate, and garbage collection as load grows.
7. Switch to a durable or memory-bounded backend when data cannot safely fit in heap.

The Map adapter is suitable for learning, testing, and temporary data inside a single JVM. Data in a Map does not automatically survive restarts and each instance has its own Map; do not use it as a shared store across instances without an external storage mechanism.

## Avoiding Stale Data from Caching

Caching can cut down repeated queries when the same ID is read frequently, but requires invalidation rules. If a service caches an entity after reading and another thread updates that entity in the repository, the cache may keep returning stale data.

Guidelines:

- Cache only high-read data with clear change semantics.
- Choose TTLs or event-driven invalidation on updates/deletes.
- Never cache a mutable entity instance and let multiple requests mutate it concurrently.
- Use cache keys with sufficient scope, such as domain type and ID when caching multiple entity types.
- Test cache updates, deletes, and expirations.

An in-JVM cache also does not synchronize automatically across instances. If multiple instances serve the same data, use a distributed cache or an appropriate invalidation policy.

## Measuring Before and After Optimization

Do not rely on gut feeling that an API is "faster." Record a baseline before changing how queries are executed:

| Metric | What to Observe |
|---|---|
| Repository/template call count | Did repeated lookups decrease? |
| Average time and high percentiles | Did p50, p95, p99 improve? |
| Entries inspected | Did the query engine scan the entire keyspace? |
| Returned entity count | Is the page size properly bounded? |
| Post-GC heap | Does long-lived data cause heap to climb steadily? |
| Allocation rate | Does the query allocate many temporary lists, comparators, or DTOs? |
| GC pauses | Does higher load trigger long pauses? |
| Cache hit/miss ratio | Does caching cut reads while keeping data fresh? |

Use Java Flight Recorder, Java Mission Control, GC logs, and your deployment environment's profiler to inspect allocations, hot methods, and wait times. When measuring, use the same dataset, request count, and JVM configuration for a fair comparison.

## Checklist for Reviewing a Slow Query

1. Is the repository being called inside a loop? Can you use `findAllById` or batch processing?
2. Is `findAll()` being called when only one entity, a few IDs, or one page is needed?
3. Can `exists` or `count` be used instead of loading full entities?
4. Does the `Predicate` handle nulls safely and avoid repeated expensive computations?
5. Does the query sort unnecessarily or across too many criteria?
6. Are `offset`/`rows` applied at the right layer by the query engine and adapter?
7. Is the Map keyspace larger than the heap limit the application can safely sustain?
8. Does the service retain collections/entities after processing completes?
9. Does caching have clear invalidation to avoid stale data?
10. Were p95, heap, and allocations measured before and after the change?

## Conclusion

Reduce repeated queries by using ID-based operations or multi-ID queries, avoid loading everything to filter in the service, pick `count`/`exists` when entities are not needed, and bound results via queries. With the Map adapter, remember that a small page size does not guarantee reading only a few entries: `Predicate` and `Sort` may still inspect many values in the keyspace. Manage heap through batching, minimizing temporary collections, setting data limits, and monitoring GC. When data outgrows what fits safely in process memory, choose a backend with appropriate querying and lifecycle support rather than blindly increasing heap without measurement.
