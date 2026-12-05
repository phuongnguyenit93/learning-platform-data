# Impact of Changing Data During Filtering, Counting, and Pagination

When data is added, deleted, or updated concurrently while an application filters, counts, and paginates, reads may observe different states of the same dataset. A query returning the exact result at the moment it runs does not mean subsequent queries will continue seeing the same result set. Therefore, the total record count, current page content, and next page content may not align completely if data changes between operations.

Spring Data KeyValue provides querying, sorting, counting, and pagination APIs through `KeyValueTemplate`, repositories, `QueryEngine`, and adapters. These abstractions do not automatically create a snapshot spanning multiple requests. Consistency within a single operation depends on the adapter and backend; to get a consistent view across multiple reads, the application must use backend-supported snapshots/transactions or design a fixed data boundary.

## 1. Why Does Changing Data Cause Pagination Results to Drift?

Suppose an active customer list is sorted by `createdAt` ascending, then by `id`. The application retrieves a 10-element page:

```java
Sort sort = Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);

KeyValueQuery<String> query = new KeyValueQuery<>(
        "status == 'ACTIVE'")
        .orderBy(sort)
        .skip(0)
        .limit(10);

Iterable<Customer> firstPage = keyValues.find(query, Customer.class);
```

After displaying the first page, the application fetches the next page with `offset = 10`. If in the meantime a new customer is added at the start of the list, existing customers' positions shift downward. The next page may contain a customer that already appeared on the first page. If a customer before the offset is deleted, a customer may shift upward and be skipped.

The issue is not a buggy `offset` calculation. Offset is always calculated over the result set visible to the query at execution time. When the result set changes, the same offset can point to different entities.

## 2. Distinguishing a Single Query from Multiple Reads

Three scopes must be distinguished:

| Scope | What Can Be Guaranteed | What Should Not Be Assumed |
| --- | --- | --- |
| Single read operation | The adapter executes the operation according to its own semantics. | Every adapter reads from an atomic snapshot. |
| Multiple operations in the same request, e.g., `count()` then `find()` | Both operations use the same adapter configuration and entity type. | Both results reflect the exact same point-in-time data. |
| Multiple requests fetching different pages | Each request can use the same filter and sort. | Pages belong to a single fixed snapshot unless the backend provides that mechanism. |

For example, a service performs two separate calls:

```java
long total = keyValues.count(Customer.class);

Iterable<Customer> page = keyValues.findInRange(
        20,
        10,
        Sort.by(Sort.Order.asc("createdAt"), Sort.Order.asc("id")),
        Customer.class
);
```

Between `count()` and `findInRange()`, another request may add or delete customers. In that case, `total` and `page` may describe two different states. If the backend does not execute both operations within the same snapshot transaction, there is no basis to treat them as an atomic statistical result.

Similarly, `Page<T>` may need to fetch page content and execute an extra count operation to build `totalElements`/`totalPages`. Depending on how the page is constructed and the repository implementation, the count operation may execute separately. If data changes between the two operations, total metadata may not correspond precisely to the retrieved page content.

## 3. Data Changes and Their Effects

### Inserting an Entity Before the Current Position

Suppose the first page contains entities `A` through `J`, and the next page uses `offset = 10`. An entity `X` is inserted at the start of the order before the second page is read:

| Time | Start of List Order | Result with Offset 10 |
| --- | --- | --- |
| Reading first page | A, B, C, D, E, F, G, H, I, J, K, L… | First page: A–J |
| After inserting X | X, A, B, C, D, E, F, G, H, I, J, K… | Second page: J, K, L… |

`J` appears twice because it shifted from position 10 to position 11.

### Deleting an Entity Before the Current Position

If `A` is deleted after the first page is displayed, trailing entities shift up by one position. The second page with `offset = 10` may start at `L`, causing `K` to never appear on any page during that browsing session.

### Entity Entering or Leaving Filter Criteria

With filter `status == 'ACTIVE'`, updating `status` from `INACTIVE` to `ACTIVE` brings an entity into the result set. Updating in the opposite direction removes an entity from the result set. If the change occurs before the next page is fetched, positions can shift and cause duplicates or omissions just like inserts/deletes.

### Modifying a Sort Property

If `createdAt`, `priority`, or another sort property is updated, the entity may move from one page to another. An already-displayed entity may reappear on a later page; an undisplayed entity may move ahead of the offset and be skipped.

### Data Changing During Counting

During concurrent writes/deletes, the count returned by `count()` may reflect states observed while counting is in progress. On backends that do not provide snapshots, do not treat that number as an exact total at a locked business point in time.

## 4. What Stable Sorting Helps With and What It Does Not Solve

Explicit sorting is a basic requirement for pagination. For example:

```java
Sort sort = Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);
```

`createdAt` defines business order; `id` serves as a tie-breaker so two entities with the same timestamp still have a deterministic order. This avoids depending on Map iteration order or arbitrary ordering returned by the adapter/backend.

However, stable sorting only defines the order of the dataset at each query execution. It does not prevent a new entity from being inserted, an old entity from being deleted, or a sort property from being updated. Thus, stable sorting reduces ordering non-determinism, yet does not create a snapshot and does not prevent offset shifting.

For continuously changing data, combine sorting with an appropriate traversal strategy, such as cursor/keyset pagination or a time-based snapshot.

## 5. Offset Pagination and Duplicates/Skips

Offset pagination selects a slice of data by skipping a number of elements in the current result set:

\[
\text{offset} = \text{pageIndex} \times \text{pageSize}
\]

It is easy to use with `KeyValueQuery.skip(offset).limit(rows)` or `findInRange(offset, rows, type)`. However, offset depends on position, and positions change when the dataset experiences inserts/deletes or when order changes.

Example with a page size of 3:

| Read | Data at Read Time | Offset | Result |
| --- | --- | ---: | --- |
| Page 0 | A, B, C, D, E, F | 0 | A, B, C |
| Entity X added at list start | X, A, B, C, D, E, F | — | — |
| Page 1 | X, A, B, C, D, E, F | 3 | C, D, E |

Entity `C` is duplicated. If `A` were deleted instead of adding `X`, page 1 at offset 3 would be `E, F` and `D` could be skipped.

For slowly changing datasets, this may be acceptable. For rapidly changing data streams, offset pagination may be unsuitable for workflows that must visit every entity exactly once.

## 6. Keyset/Cursor Pagination Reduces Position-Shift Impact

Keyset pagination determines the next page based on values of the last read entity, rather than the number of elements to skip. If sorting by ascending `id` and IDs match the traversal order, the cursor can store the last ID of the previous page:

```text
First page: id > ""            ORDER BY id ASC LIMIT 20
Next page:  id > "customer-20" ORDER BY id ASC LIMIT 20
```

With multi-property sorting, the cursor must store the entire sort tuple. For example, sorting by `createdAt ASC, id ASC`, the logical continuation condition is:

```text
createdAt > lastCreatedAt
OR (createdAt = lastCreatedAt AND id > lastId)
```

This tuple condition avoids offset dependency and is usually more stable when new entities are inserted before the cursor. However, keyset pagination does not create a snapshot:

- Entities inserted after the cursor can appear on later pages.
- Entities inserted before the cursor will not appear in the remaining traversal.
- Entities deleted before being read will no longer appear in results.
- Entities whose filter or sort properties change can enter or leave the traversal stream.

Keyset is appropriate when you need to continue from the last read position and accept new data after the cursor under the chosen rules. It does not replace a snapshot transaction if business logic requires all pages to reflect the exact same data state.

Not every `KeyValueAdapter` provides native cursors. With the Map adapter, the application can construct continuation predicates if the query engine supports the required comparisons, though actual cost and semantics must be evaluated. Do not assume `Pageable` automatically turns into keyset pagination.

## 7. Using Watermarks or Timestamps to Bound Scope

One way to reduce drift is to fix a timestamp when starting a job. For example, when starting a report export, capture `asOf = now()` and only select entities with `createdAt <= asOf`:

```java
Instant asOf = clock.instant();

// All pages of the report use the same asOf timestamp.
// Logical criteria: status == ACTIVE AND createdAt <= asOf
```

A watermark excludes entities created after the job begins from the report set. However, filtering solely by `createdAt` is insufficient if older entities can still be deleted or have their status updated. For reproducible results, additional conditions are needed:

- Filter and sort properties do not change while the report runs, or data is historically versioned.
- Entities are not physically deleted before the job reads them, or the backend retains tombstones/versions.
- All pages use the same watermark and filter conditions.
- Rules for handling late-arriving records are clearly defined.

A watermark bounds business scope by time; it does not automatically create a physical snapshot of data.

## 8. When Is a True Snapshot Needed?

If the requirement is "every page and total count must reflect the exact same data state," a backend-guaranteed snapshot mechanism is necessary. Depending on technology, you can use:

- Transactions with an isolation level providing a consistent snapshot for related reads.
- Database snapshots/read timestamps if supported by the backend.
- Materialized snapshots: copy the list of IDs or export data into a separate storage area and paginate over that snapshot.
- Versioned data or event logs to reconstruct state at a specific point in time.

Spring Data KeyValue is a data access abstraction; do not assume `KeyValueTemplate` automatically opens a snapshot transaction on every adapter. If the backend or adapter lacks transaction/snapshot support, the application must choose materialization or accept weaker consistency.

With an in-JVM Map adapter, you can temporarily pause writes and copy the ID/value set into a separate collection to build a snapshot for a short-lived job. This consumes memory proportional to snapshot size and is only consistent if copying is protected against concurrent writes via an appropriate synchronization mechanism. Local locking does not protect across separate processes because each process has its own Map.

## 9. Treating `count` and Page Content as Values from Different Times

When returning data for an API, consider what `totalElements` means. If the backend does not provide snapshots, the total count can change immediately after returning a response. A client might receive `totalElements = 100`, yet when requesting the next page only 99 entities remain.

Design options:

| Product Need | Appropriate Representation |
| --- | --- |
| General operational lists where data can change | Return current page content and total; accept that total may change on subsequent requests. |
| Only need to know if more data can be loaded | Use `Slice`/hasNext or a cursor if supported by the repository/adapter, avoiding reliance on exact totals. |
| Reports requiring exact figures at a point in time | Use a backend transaction snapshot, read timestamp, or materialized snapshot. |
| Exports needing to process the full dataset without duplicates | Create an ID/version snapshot or use keyset pagination on data with suitable update rules. |
| Dashboards accepting approximate figures | Clearly state the statistics timestamp and refresh frequency. |

Do not use `totalElements` to drive a financial workflow or exact reconciliation if the backend does not guarantee a snapshot covering both count and data. For such workflows, design transactions or snapshots at the storage layer.

## 10. Map Adapter and Concurrent Updates

The default Map adapter stores data in process memory. The underlying Map structure supports concurrent collection-level access, yet collection thread safety does not equate to snapshot isolation for queries.

With a `ConcurrentHashMap`-backed structure, iterators are *weakly consistent*: iterators do not throw `ConcurrentModificationException` merely because the map is modified concurrently, and may observe some changes made during traversal. They do not promise that the entire traversal sees one atomic state at a single point in time. Operations such as `size()` during concurrent updates should likewise not be treated as an exact snapshot for a business checkpoint.

This matters when the query engine filters or counts entries while another thread writes or deletes. Results may reflect states observed during execution, depending on implementation. Do not infer transaction or snapshot consistency solely because the Map adapter uses a thread-safe data structure.

Additionally, each JVM's Map store is independent. If an application runs multiple instances, each instance can return different counts and pages because in-memory Maps are not automatically shared. For multiple instances to see the same state, a shared backend is required.

## 11. Application-Level Strategies to Reduce Drift

Choose measures according to the consistency level required by business logic:

1. **Always use stable sorting:** add ID or a unique key as a tie-breaker so order does not depend on iteration order.
2. **Keep filters consistent:** store criteria, tenant, status, and watermark in the pagination token so requests use the same scope.
3. **Bound traversal duration:** for batch reading jobs, process quickly and checkpoint cursors to shrink the window in which data can change.
4. **Use keyset/cursor when appropriate:** avoid shifts from large offsets and inserts prior to already-read positions.
5. **Use snapshots for accuracy-critical workflows:** choose transactions/read timestamps or materialize data.
6. **Distinguish live figures from snapshot figures:** return the count calculation timestamp or mark results as near-real-time data.
7. **Do not rely on check-then-act:** if a workflow requires uniqueness or exact count-then-update, use atomic operations/transactions provided by the backend.

## 12. Example Pagination Token with Cursor and Watermark

An API can return a token containing the continuation marker and job start timestamp:

```json
{
  "status": "ACTIVE",
  "asOf": "2026-11-28T10:00:00Z",
  "lastCreatedAt": "2026-11-28T09:42:00Z",
  "lastId": "customer-204",
  "pageSize": 50
}
```

The next request sends this token back. The server uses the same `status`, `asOf`, and sort tuple to build a continuation condition after `(lastCreatedAt, lastId)`. Tokens should be signed or validated if clients are not permitted to alter filters, tenants, or data boundaries. The token only stores continuation position and logical scope; it does not store an entity snapshot by itself.

If the backend supports snapshot IDs or transaction tokens, you can include the snapshot identifier in the token so all pages read from the same snapshot. If the backend lacks that capability, explicitly document the result as a cursor over changing data, not a snapshot.

## 13. Testing When Data Changes Between Reads

Tests should simulate changes precisely between count and page fetches or between two pages. Example with offset pagination:

The example assumes a test entity `Customer` with `@KeySpace("customers")`, an `id` property annotated with `@Id`, and a constructor `Customer(String id, String email, String status)`.

```java
// Step 1: create A, B, C, D, E, F in ID order.
Iterable<Customer> page0 = keyValues.findInRange(
        0, 3, Sort.by(Sort.Order.asc("id")), Customer.class);

// Step 2: insert an entity with an ID preceding existing entities.
keyValues.insert(new Customer("00", "new@example.test", "ACTIVE"));

// Step 3: read the next page on the modified dataset.
Iterable<Customer> page1 = keyValues.findInRange(
        3, 3, Sort.by(Sort.Order.asc("id")), Customer.class);
```

With initial data `A, B, C, D, E, F`, the first page contains `A, B, C`. After inserting `00`, the order becomes `00, A, B, C, D, E, F`; the second page at offset 3 starts with `C`, so `C` is duplicated.

Add dedicated tests for:

- Inserting an entity before the offset between two pages.
- Deleting an entity before the offset between two pages.
- Updating a filter property so an entity enters/leaves the result set.
- Updating a sort property so an entity moves between pages.
- Adding/deleting an entity between `count()` and `find()`.
- Two concurrent requests querying the same Map store.
- Cursor/keyset when adding entities before and after the cursor.
- Snapshot/materialized results when reproducible output must be guaranteed.

Tests should verify behavior acceptable to the application and should not assert a specific concurrent outcome if the adapter does not provide a snapshot contract. With the Map adapter, you can test sequential mutation scenarios between two calls to deterministically reproduce offset shifts.

## 14. Checklist for Designing Filtering, Counting, and Pagination on Mutable Data

- Determine whether the endpoint needs near-real-time data or a consistent snapshot.
- Use stable sorting and a unique tie-breaker.
- Keep the same filter and watermark throughout a browsing session.
- Understand that count and page content may be read at different points in time.
- Do not assume `Page<T>` provides a snapshot transaction by itself.
- Choose offset for slowly changing datasets; consider cursor/keyset for frequently changing streams.
- Use snapshot transactions or materialization when business logic requires exact point-in-time results.
- With the Map adapter, distinguish thread-safe collections from snapshot isolation.
- When running multiple instances, use a shared backend if a unified data view is required.
- Write tests simulating inserts, deletes, and updates between reads.

Filtering, counting, and paginating over changing data are operations that read potentially differing states. Stable sorting establishes order; cursors reduce offset position drift; watermarks bound part of the scope; only backend snapshots can guarantee multiple reads reflect a single state. Choose the consistency level based on business requirements and the true capabilities of the adapter/backend.

## References

- [Spring Data KeyValue — Template API, querying, sorting, and pagination](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Repository query methods](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-methods-details.html)
- [Java API — `ConcurrentHashMap` consistency guarantees](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
