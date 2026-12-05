# Cost of Filtering, Counting, Sorting, and Pagination on Maps

In the **SPRING_DATA_KEY_VALUE** module, data is accessed via entities, keyspaces, `KeyValueTemplate`, and repositories. When using a Map-backed adapter, entries are held in the process memory. Direct lookup by ID typically leverages the Map structure, whereas filtering by properties, conditional counting, sorting, and pagination may require scanning or creating temporary collections on the heap.

What needs to be evaluated is not just the latency of a single call. A list-reading request can simultaneously consume CPU for filtering/sorting, heap for holding results and pagination metadata, and garbage collection time when temporary collections are reclaimed. As the number of entities grows, these costs can become the primary bottleneck of the Map adapter.

## 1. Data Model and Analytical Notation

Imagine a Map adapter storing multiple keyspaces, where each keyspace holds ID–entity pairs:

```text
MapKeyValueAdapter
├── keyspace "customers"
│   ├── "c-001" -> Customer
│   ├── "c-002" -> Customer
│   └── ...
└── keyspace "orders"
    ├── "o-001" -> Order
    └── ...
```

In the sections below, we use the following notation:

- (n): number of entities in the keyspace being queried.
- (m): number of entities remaining after filtering, with (0 \le m \le n).
- (k): number of conditions or properties participating in comparisons.
- (p): size of one page.
- (o): page offset, typically `pageNumber × pageSize`.

This is a common cost analysis model when an adapter performs operations on an in-memory Map. Actual complexity depends on the implementation, data types, comparators, how the query engine processes queries, and object sizes. Adapters using indexes or dedicated backends may have different costs.

## 2. Lookup by ID vs. Filtering by Property

Maps are designed for key lookup. With a hash-based Map, `get`, `containsKey`, or update operations by ID typically have an average cost near (O(1)), provided the hash function distributes well and collisions are not excessive.

Example:

```java
Optional<Customer> customer = customerRepository.findById("c-001");
boolean exists = customerRepository.existsById("c-001");
```

These two operations can access the entry directly by ID in the entity's keyspace.

Querying by a property such as `status = ACTIVE` is different:

```java
Iterable<Customer> activeCustomers =
        customerRepository.findByStatus("ACTIVE");
```

If the adapter has no secondary index for `status`, it must inspect the entities in the keyspace to find matching records. With (n) entities, a simple filter typically costs (O(n)). Increasing the number of conditions can increase the evaluation cost per entity, while still having to scan nearly the entire dataset.

Do not treat every query method as a direct Map lookup. Only conditions based on IDs or actual index structures can avoid scanning the entire keyspace.

## 3. Cost of Property-Based Filtering

With an equality condition like `findByStatus("ACTIVE")`, the query engine needs to determine which entities have a `status` property matching the value. Without an index, each entity is checked once:

```text
n entities in keyspace
        |
        v
   check status
        |
        +---- match ------> add to results
        |
        +---- no match ---> skip
```

The cost is close to (O(n)), excluding property access, type conversion, or value comparison costs. With (k) conditions combined using AND/OR, a simple model is (O(n \times k)) when each condition has constant cost. Evaluation may short-circuit when an AND branch is already false, but you should not rely on that as a performance guarantee.

Example query using `KeyValueTemplate`:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE")
        .and("region").is("north");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Iterable<Customer> result =
        keyValueTemplate.find(query, Customer.class);
```

Without an index, adding `region` narrows the results but does not necessarily reduce the number of entities that must be read and inspected. It increases the evaluation work per entity.

### Condition Selectivity

Selectivity indicates what percentage of data a condition retains. If a keyspace has 100,000 entities and the condition only retains 100 entities, (m = 100), yet the adapter may still have to inspect all 100,000 entities to find them.

Therefore, a small result set does not imply a cheap query. When a workload frequently filters by a property, consider an index or a storage structure tailored to that property.

## 4. Cost of Counting

Counting all entities in a keyspace can be very cheap if the adapter calls `size()` directly on the corresponding Map. With a Map structure that tracks its size, this operation is usually near (O(1)):

```java
long totalCustomers = customerRepository.count();
```

However, not every adapter can return the count directly. A custom adapter might have to read or iterate over entries to count them, raising the cost to (O(n)). Therefore, distinguish the `count` contract from how the adapter implements it.

Conditional counting usually differs from counting everything. For example, counting `ACTIVE` customers without an index requires scanning entities and evaluating the condition, typically (O(n)):

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

long activeCount = keyValueTemplate.count(query, Customer.class);
```

When building a `Page<T>`, the framework may need the total element count to populate `getTotalElements()` and `getTotalPages()`. Computing the total may trigger a separate count pass in addition to fetching the page content. For unindexed filter queries, this can mean another full scan.

If counts are requested frequently and update lag is acceptable, consider caching or maintaining a precomputed counter. However, the counter must be updated consistently on inserts, updates that change group membership, deletes, and data recovery. An inaccurate counter is more dangerous than a slow count.

## 5. Cost of Sorting

If the backend does not have a sorted data structure or an index supporting the requested order, the adapter needs to collect matching elements and then sort them in memory.

With (m) elements after filtering, general sorting typically costs around (O(m \log m)). Multi-property comparators must also evaluate secondary properties when preceding properties are equal.

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastName"),
        Sort.Order.asc("firstName"),
        Sort.Order.asc("id")
);

Iterable<Customer> customers = customerRepository.findAll(sort);
```

Adding ID as the final criterion makes the ordering deterministic when multiple customers share the same name. Still, sorting by an unindexed field may require scanning and sorting all (n) entities.

### Memory Cost of Sorting

Sorting typically requires storage for references or a copy of the collection to sort. With (m) results, this auxiliary space typically grows as (O(m)), in addition to the entities already retained by the Map on the heap. If concurrent requests produce many large sorted results, total temporary heap usage can spike rapidly.

### Comparators Also Have Costs

Comparing long strings, case normalization, date-time conversions, or nested property comparisons can be much more expensive than integer comparisons. If a comparator performs conversions or repeated computations on every comparison, total CPU usage can increase substantially.

Normalize data at write time, choose fields with clear comparison rules, and avoid custom comparators that perform I/O or heavy logic.

## 6. Cost of Offset Pagination

`PageRequest` specifies the page number, page size, and can carry a `Sort`:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("createdAt"), Sort.Order.asc("id"))
);
```

The first page has offset 0. Page 100 with size 20 has offset 2,000. A backend with an appropriate index can skip a portion of data efficiently. With a Map adapter, however, if filtering and sorting are done in memory, the adapter may have to process most or all of the keyspace before slicing from `offset` to `offset + pageSize`.

A typical cost model for filter + sort + offset pagination is:

1. Scan (n) entities to filter: (O(n)).
2. Sort (m) results: (O(m \log m)).
3. Slice the page: (O(p)) to construct the page content once results exist, plus any skipping cost depending on the collection structure.
4. Count total elements if `Page` metadata is needed: may add another (O(n)) pass for the filter condition.

Thus, incrementing `pageNumber` does not necessarily mean the backend merely reads 20 additional entities. Deep pages may still require processing the entire dataset and skipping a large prefix.

## 7. Summary of Typical Complexities

The table below is a reference model for Map-backed storage when no secondary index exists and the adapter must process queries in memory:

| Operation | Typical Time Cost | Auxiliary Memory | Notes |
|---|---:|---:|---|
| `findById` / `existsById` | Average (O(1)) | (O(1)) | Hash lookup by ID |
| Full-keyspace `count()` | (O(1)) if using Map size; may be (O(n)) if iterating | (O(1)) or implementation-dependent | Check how the adapter implements it |
| Filter by property | (O(n)) | (O(m)) if materializing results | Without an index, each entity must be checked |
| Conditional count | (O(n)) | Can be (O(1)) if only incrementing a counter; engine-dependent | No need to hold all results when only counting |
| Full sort | (O(n \log n)) | Typically (O(n)) | Requires comparator and sorting buffer |
| Filter then sort | (O(n + m \log m)) | Typically (O(m)) | (m) is the number of filtered results |
| Filter + sort + page | Typically (O(n + m \log m)), plus possible count | Typically (O(m)) | `Page` does not guarantee streaming |
| Read all `findAll` | (O(n)) to iterate | Depends on result materialization | No default element count limit |

This is not a complexity guarantee of the `KeyValueAdapter` interface. Other adapters may use indexes, cursors, native queries, or remote servers, resulting in different characteristics. Use this table to identify potentially expensive paths, then measure against your actual implementation.

## 8. Memory Cost of Map-Backed Storage

The Map adapter keeps data in the JVM heap. Memory usage is not limited to entity payloads:

- Entity objects and their child objects.
- Map entries/nodes, hashes, and references.
- Keyspace Maps and ID keys.
- Temporary collections created by filtering, sorting, pagination, or DTO mapping.
- Metadata and auxiliary objects created by the mapping/query engine.
- Copies or serialized payloads if created by the adapter/backend.

With (n) entities, memory typically grows nearly linearly with object count and size. If each entity holds nested collections or large strings, total heap can be far larger than the entry count suggests.

When multiple concurrent requests execute large queries, each request can allocate its own temporary collections. For example, 10 concurrent requests sorting 100,000 entities can create multiple reference arrays and trigger GC pressure even though the underlying data is stored only once in the Map.

The Map adapter also does not automatically enforce TTLs, capacity limits, or eviction policies driven by business rules. If data grows unbounded, the heap can be exhausted and the process can hit `OutOfMemoryError`.

## 9. Example Combining Filtering, Sorting, and Pagination

The following example finds active customers, sorts by creation time and ID, and fetches a page:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 25, sort);
Page<Customer> page =
        keyValueTemplate.find(query, Customer.class, pageable);
```

To read the page data:

```java
List<Customer> content = page.getContent();
long total = page.getTotalElements();
boolean hasNext = page.hasNext();
```

With the Map adapter, treat this call as a query that may need to scan the keyspace, filter, sort, and compute totals. `Page` is a result structure with metadata; it does not prove that the backend only loaded 25 objects.

## 10. Avoiding Expensive Usage Patterns

### Calling findAll Then Manually Filtering, Sorting, and Paginating on Every Request

```java
List<Customer> page = StreamSupport
        .stream(customerRepository.findAll().spliterator(), false)
        .filter(customer -> "ACTIVE".equals(customer.getStatus()))
        .sorted(Comparator.comparing(Customer::getCreatedAt).reversed())
        .skip(2_000)
        .limit(25)
        .toList();
```

The code above is readable, but it can hold all intermediate results in memory. `sorted()` must consume the entire stream before emitting the first element; `skip()` with a large offset does not reduce the preceding sort cost.

If the adapter/query API supports criteria, sorting, and pageable, express the query centrally through the template/repository. However, with the Map adapter, passing those parameters into the API does not automatically turn the operation into an index scan or streaming execution.

### Fetching an Entire Page Just to Count

If you only need a count, use the appropriate count API rather than loading all entities and calling `size()` on a newly created `List`. For conditional counts, still account for potential keyspace scanning.

### Sorting by an Unstable Field

Sorting by a non-unique property can cause the relative order of tied records to vary between calls. When paginating, add ID or a unique key as a tie-breaker.

## 11. Optimizing by Narrowing the Dataset

Simple measures are often the most effective:

1. Look up by ID when the use case already knows the ID instead of reading everything and searching in Java.
2. Use keyspaces that reflect data groups with distinct lifecycles and access patterns.
3. Enforce page size limits at the API/service layer.
4. Avoid calling `findAll` repeatedly on every request when data is large.
5. Only request sorting when the UI or business logic genuinely requires it.
6. Only materialize into a `List` when multiple passes or indexed access are needed.
7. Clean up temporary data according to its lifecycle and cap the number of allowed entries.

Do not split keyspaces arbitrarily. Partitioning should be based on actual queries, lifecycles, or access controls; too many namespaces can increase management and migration complexity.

## 12. When Should You Add a Secondary Index?

If a property is frequently used for filtering and the entity count is large, you can maintain a secondary index in the adapter or a dedicated storage layer. For example:

```text
customersByStatus
├── ACTIVE -> {c-001, c-007, c-010}
└── SUSPENDED -> {c-002, c-008}
```

When updating a `Customer`, the application must update both the primary Map and the secondary index:

1. Read the old status.
2. Remove the ID from the old index group if the indexed property changed.
3. Write the new entity.
4. Add the ID to the new index group.

An index narrows the candidate set when querying by `status`, but introduces extra memory and write overhead. If updating the primary Map succeeds while updating the index fails, the index can become inconsistent. Synchronization, repair, or index rebuild mechanisms are required; across multiple instances, you need a backend supporting atomic updates or a suitable consistency design.

Do not build secondary indexes prematurely if the workload has not demonstrated the need. Measure query frequency, selectivity, write rate, and index maintenance cost before deciding.

## 13. Optimizing Frequent Counts

If the application continuously needs counts by status, you can maintain per-group counters instead of scanning every entity each time. For example, store the count of `ACTIVE` customers.

A counter is only accurate if every change affecting the group is handled: inserts, deletes, status transitions, data imports, and post-failure rebuilds. Updating the counter and entity requires the same atomic mechanism if strict accuracy is required. An `AtomicLong` inside a single JVM does not synchronize across multiple instances and loses its value on restart.

If approximate or slightly stale numbers are acceptable, you can recompute periodically and cache the result. Clearly document the acceptable lag so users do not mistake the metric for real-time exactness.

## 14. Deep Pagination and Keyset Pagination

Offset pagination is easy to use, but deeper pages can become increasingly expensive if the adapter must iterate and skip many results. Keyset pagination, instead of sending an offset, uses the values of the last element from the previous page as a bookmark for the next page.

Example ordering by `createdAt` and `id`:

```text
Previous page ended at:
createdAt = 2026-11-28T10:00:00Z
id        = c-050

The next page only retrieves records after that value pair
in the chosen sort order.
```

Keyset pagination can reduce skipping overhead if the backend supports range predicates and indexes on the sort fields. However, standard `Pageable`/`PageRequest` APIs model page/offset pagination; do not assume the Map adapter natively supports cursors or keysets. Custom repository/query extensions and dedicated index structures may be needed.

## 15. Data Changes During Pagination

If records are added, deleted, or have their sort property modified between two requests, the next page can shift. An entity may appear again or be skipped when using offset pagination over continuously changing data.

Ways to reduce this risk:

- Use a stable sort with a unique tie-breaker.
- Only paginate over relatively static datasets if the use case allows.
- Use snapshots/versions or a backend with consistent reads when exact reporting is required.
- Consider keyset pagination with appropriate indexes for frequently changing data streams.

`ConcurrentHashMap` makes individual Map operations thread-safe at the structural level; it does not turn iterating over the entire keyspace into an atomic snapshot.

## 16. Benchmarking Performance and Monitoring Memory

Do not pick optimization thresholds based solely on entity count. Measure under a realistic workload:

| Metric | Meaning |
|---|---|
| Latency p50/p95/p99 | Typical query time and slow tail requests |
| CPU time | Cost of filtering, comparing, and sorting |
| Heap used / committed | Heap currently used and committed |
| Allocation rate | Rate of temporary object/collection creation |
| GC pause and frequency | Garbage collection pressure from large queries |
| Entities per keyspace | Actual data scale |
| Query rate and concurrency | Request frequency and concurrent request count |

Measure each workload separately: ID lookup, single-property filter, multi-condition filter, count, sort, first page, and deep pages. Then gradually increase entity count and concurrency to find where latency or heap spikes.

With the Map adapter, the base data already resides on the heap. When measuring, distinguish baseline Map heap from temporary allocations caused by queries. Looking only at total heap after a run can make it hard to tell whether temporary collections were freed or remain referenced.

## 17. When Is Map No Longer Suitable?

Consider another backend when one or more of the following signs appear:

- The keyspace is large enough that scanning for filter/sort pushes p95/p99 over budget.
- Data grows continuously without a safe heap bound.
- Concurrent requests sorting or paginating create allocation/GC pressure.
- Property queries need backend-side indexing and filtering.
- Efficient deep pagination, cursors, or true streaming is required.
- Multiple instances must share data and update it consistently.
- Data must survive restarts, backups, and restores.

A backend with indexes does not automatically solve everything; indexes must be chosen for the workload, and write and storage costs must be checked. However, for large datasets, a store with a native query engine, indexes, and pagination is usually more suitable than scanning an in-heap Map on every request.

## 18. Query Cost Assessment Checklist

| Question | What to Determine |
|---|---|
| Querying by ID or by property? | ID lookup is usually cheaper than field scanning |
| How many entities are in the keyspace? | Estimate (n) and growth rate |
| Does the condition have an index? | If not, expect to scan much or all of the keyspace |
| How is count implemented? | Using Map size, counter, or full scan |
| How many results are sorted? | Estimate (m \log m) and auxiliary memory |
| Is page size bounded? | Set safe limits at the API/service layer |
| Are there deep pages? | Evaluate offset cost and consider keyset/cursor |
| Does the page need a total count? | Total count may trigger an extra scan pass |
| Do many large queries run concurrently? | Measure allocation rate, heap, and GC |
| Must data be durable or shared across instances? | Choose a suitable backend instead of a local Map |

On a Map, ID lookup generally leverages the hash structure; property filtering usually requires scanning, sorting can require (O(m \log m)), and pagination does not guarantee reading only the page's elements. Full-keyspace `count()` can be cheap if the adapter reads Map size directly, while conditional counts usually require scanning data. Account for temporary heap, concurrent requests, and `Page` metadata costs, then measure against your actual adapter before deciding whether to stay on Map or move to a backend with proper indexes and pagination.
