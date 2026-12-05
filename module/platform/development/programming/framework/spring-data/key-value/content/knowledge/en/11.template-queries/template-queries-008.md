# Limiting Results with `offset`, `rows`, `skip`, and `limit`

Spring Data KeyValue allows limiting the number of entities returned by a query. In `KeyValueQuery`, `offset` specifies the number of elements to skip before returning results, while `rows` specifies the maximum number of elements to read. The two fluent methods `skip(offset)` and `limit(rows)` set these respective values. When you only need a contiguous slice by entity type, `KeyValueOperations` also provides `findInRange(offset, rows, type)` and an overload accepting `Sort`.

These properties are useful when splitting data into batches, building pagination, or capping result counts to avoid loading all entities into application memory. They should be combined with a deterministic sort order so repeated queries return consistent slices of data.

## 1. Meaning of `offset` and `rows`

Two values control which slice of results is selected:

- **`offset`** is the number of initial elements to skip in the result set matching the query condition.
- **`rows`** is the maximum number of elements to retrieve after skipping `offset` elements.

For example, if there are 100 customers after filtering and sorting, `offset = 20` and `rows = 10` will retrieve the slice spanning positions 21 through 30 in that result order.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `offset` | `long` | Number of elements to skip. |
| `rows` | `int` | Maximum number of elements to read. |

`offset` uses `long` to represent large positions in a dataset; `rows` uses `int` since it bounds the number of elements returned in a single read. The `rows` value is an upper limit, so if fewer elements remain, the actual result will be shorter.

## 2. Using `skip()` and `limit()` in `KeyValueQuery`

`KeyValueQuery<T>` stores the criteria, sort, offset, and rows of a query. Two fluent methods let you set the result range directly on the query object:

```java
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'")
        .skip(20)
        .limit(10);
```

In this example:

- The criteria selects entities whose `status` equals `ACTIVE`.
- `skip(20)` skips the first 20 matching entities.
- `limit(10)` caps the result at up to 10 subsequent entities.

`skip(long)` is a convenience method that calls `setOffset(long)`. `limit(int)` calls `setRows(int)`. They assign the corresponding value on the query object; calling the method again replaces the previous value rather than accumulating another skip or limit segment.

You can set the same values using setters:

```java
KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'");
query.setOffset(20);
query.setRows(10);
```

Both approaches have the same meaning. Use the fluent chain when constructing concise queries; use setters when building a query across multiple steps or when the values are computed separately.

## 3. Executing the Query with `KeyValueOperations.find()`

After building `KeyValueQuery`, pass the query and entity type into `find()`:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Service;

@Service
public class CustomerQueryService {

    private final KeyValueOperations keyValues;

    public CustomerQueryService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Iterable<Customer> findActiveCustomers(long offset, int rows) {
        KeyValueQuery<String> query = new KeyValueQuery<>(
                "status == 'ACTIVE'")
                .skip(offset)
                .limit(rows);

        return keyValues.find(query, Customer.class);
    }
}
```

`find(query, Customer.class)` returns an `Iterable<Customer>` containing entities matching the criteria within the bounded range. The `Customer.class` type helps Spring Data identify entity metadata and the corresponding keyspace.

The example assumes the entity has a `status` property and that the query engine can access it. With the default SpEL query engine, properties used in criteria need getters and setters. An adapter may provide its own query engine, so exact query capabilities also depend on the configured implementation.

## 4. Combining Offset/Rows with Sorting

Using offset and rows without sorting can make page reads unstable. Iteration order in a Map or a backend without a guaranteed natural order can change between queries. In that case, an entity could appear on two pages or be skipped if the order shifts while the application paginates.

Sort by a stable property and add a uniquely distinguishing property as a secondary criterion. For example, sort by `createdAt`, then by `id`:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

Sort sort = Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);

KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'")
        .orderBy(sort)
        .skip(20)
        .limit(10);

Iterable<Customer> customers = keyValues.find(query, Customer.class);
```

`orderBy(sort)` adds sorting information to the query. If a sort is already set, this method appends additional sort orders; `setSort(sort)` replaces the entire current sort. When using SpEL for sorting, properties need getters and setters as required by the default query engine.

Sorting by a property that can have duplicate values, such as `createdAt`, is not enough to establish a unique order. Adding `id` as a tie-breaker gives each entity a more deterministic position. This is especially important when the application reads multiple consecutive pages.

## 5. Using `findInRange()` When Criteria Are Not Needed

If you only need a slice of entities by type without filtering by criteria, `KeyValueOperations` provides `findInRange`:

```java
Iterable<Customer> firstBatch =
        keyValues.findInRange(0, 20, Customer.class);

Iterable<Customer> nextBatch =
        keyValues.findInRange(20, 20, Customer.class);
```

API signature:

```java
<T> Iterable<T> findInRange(long offset, int rows, Class<T> type);
```

Overload with sorting:

```java
<T> Iterable<T> findInRange(
        long offset,
        int rows,
        Sort sort,
        Class<T> type);
```

Example retrieving the next 20 customers ordered by ID:

```java
Iterable<Customer> customers = keyValues.findInRange(
        20,
        20,
        Sort.by(Sort.Order.asc("id")),
        Customer.class
);
```

`findInRange` is a convenient call for range-only queries. In the `KeyValueTemplate` implementation, this method creates a `KeyValueQuery`, sets offset via `skip(offset)` and rows via `limit(rows)`, and executes the query. When you need to combine criteria, sorting, and limits, construct a `KeyValueQuery` and call `find(query, type)`.

## 6. Calculating Offset for Pagination

In paginated interfaces, users typically choose a page number and page size. If page numbers start at 0, the formula is:

\[
\text{offset} = \text{page} \times \text{pageSize}
\]

For example, a page index of `3` (the fourth displayed page) with size 10 has `offset = 30`. If the UI numbers pages starting at 1, the corresponding formula is:

\[
\text{offset} = (\text{pageNumber} - 1) \times \text{pageSize}
\]

Keep page numbering conventions consistent between the API and UI. A common bug is receiving a 1-based `pageNumber` while directly applying the 0-based multiplication formula, causing the first page to be skipped.

Example calculating offset and calling the template:

```java
public Iterable<Customer> getPage(int pageNumber, int pageSize) {
    if (pageNumber < 0) {
        throw new IllegalArgumentException("pageNumber must be >= 0");
    }
    if (pageSize <= 0) {
        throw new IllegalArgumentException("pageSize must be > 0");
    }

    long offset = (long) pageNumber * pageSize;

    return keyValues.findInRange(
            offset,
            pageSize,
            Sort.by(Sort.Order.asc("id")),
            Customer.class
    );
}
```

Casting `pageNumber` to `long` before multiplying avoids integer overflow when computing the offset. In APIs accepting parameters from clients, also validate a maximum page size to prevent a single request from asking for too much data.

## 7. Default Values and Parameter Boundaries

According to the Javadoc of `KeyValueQuery`:

- `getOffset()` returns a negative value if offset has not been set. A negative offset means no elements are skipped.
- `getRows()` returns a negative value if rows has not been set. A negative rows value means all matching elements are retrieved.
- `setOffset(offset)` uses a negative value to indicate no offset is applied.
- `setRows(rows)` uses a negative value to indicate no limit on the number of elements.

In application code, pass validated non-negative offsets and positive row counts. Do not use negative values for normal pagination, because they mean disabling the limit and can yield larger results than expected.

Common input checks:

```java
if (offset < 0) {
    throw new IllegalArgumentException("offset must be >= 0");
}
if (rows <= 0) {
    throw new IllegalArgumentException("rows must be > 0");
}
```

The Javadoc describes negative values as an unbounded state; do not assume every adapter handles other unusual values identically. Use valid values per the API contract and verify the behavior of the adapter in use.

## 8. Combining Criteria, Sort, and Limits

A practical query often combines three parts:

1. **Criteria:** determines which entities are selected.
2. **Sort:** determines the order of matching entities.
3. **Offset/rows:** selects a slice within that order.

Example retrieving 25 orders with status `PAID`, newest first, with ID as a secondary criterion:

```java
KeyValueQuery<String> query = new KeyValueQuery<>(
        "status == 'PAID'")
        .orderBy(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("id")
        ))
        .skip(50)
        .limit(25);

Iterable<Order> orders = keyValues.find(query, Order.class);
```

The query engine receives the criteria, sort, offset, and rows to execute over the corresponding keyspace. When writing a custom adapter or query engine, ensure these components are applied consistently. If an adapter ignores offset or rows, the limits requested by the caller will not be honored.

## 9. Costs and Limitations of Offset Pagination

Offset pagination is simple to implement, but large offsets can make queries expensive. A query engine may need to scan or sort many elements before skipping the leading items. Actual cost depends on storage structure, query engine, sorting/indexing capabilities, and how the adapter executes.

With the default Map adapter, data resides in an in-memory Map and querying/sorting is handled by the query engine. An API returning a slice does not mean the underlying processing touches only `rows` elements. When data grows large, measure execution time and memory usage instead of assuming offset/limit always has fixed cost.

If users frequently jump to very deep pages, consider cursor- or keyset-based traversal when supported by the backend and repository. This approach uses the value of the last record from the previous page as a bookmark for the next query instead of skipping a large number of elements. Not every KeyValue adapter provides native cursor/keyset support; check actual capabilities before designing around it.

## 10. Data Changing Between Page Fetches

Even when sorted, offset pagination can still shift if data is inserted or deleted between two requests. For example, a client reads the first page with `offset = 0`, and then a new entity is inserted at the start of the ordering. When the client reads the next page with `offset = 10`, an entity that appeared on the previous page may repeat.

To reduce risk:

- Use a deterministic sort with a unique tie-breaker.
- If consistent reporting is required, identify a snapshot or point-in-time cutoff supported by the backend.
- For continuously changing data streams, consider cursor/keyset pagination if the adapter can express continuation conditions.
- Avoid assuming multiple independent pagination requests read the exact same snapshot.

The Map adapter does not automatically provide transactional snapshots across a sequence of pagination requests. If the application requires stronger consistency, that requirement must be met by the backend or a dedicated data-coordination layer.

## 11. Common Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Results always start from the first element | `skip()` was not called on the query or offset was not set | Check `getOffset()` and the passed value. |
| More results than expected | `limit()`/`setRows()` was not applied or rows has a negative value | Check `getRows()` and ensure rows is positive. |
| Next page has duplicates or missing entities | Unstable sorting or data changed between requests | Add a unique tie-breaker and consider cursors/snapshots. |
| Result order changes across calls | Relying on Map/backend natural iteration order | Pass an explicit `Sort`. |
| Property sort or criteria does not work | Query engine cannot access property or adapter supports it differently | Check getters/setters and query engine capabilities. |
| Deep pages respond slowly | Large offset requires scanning/sorting many elements | Measure performance; consider keyset/cursor if backend supports it. |
| First page is skipped | Confusing 1-based page numbers with 0-based indices | Standardize conventions and the offset calculation formula. |

## 12. Checklist for Using `offset`, `rows`, `skip`, and `limit`

- Use `offset` to skip a specified number of elements.
- Use `rows` to cap the maximum number of entities read.
- Use `skip(offset)` and `limit(rows)` to set both properties on `KeyValueQuery`.
- Use `findInRange(offset, rows, type)` when you only need a slice by type.
- Use `find(query, type)` when combining criteria, sorting, and limits.
- Sort by a stable property and add ID as a tie-breaker.
- Validate non-negative offset, positive rows, and maximum page size.
- Use `long` when calculating offset to avoid integer overflow.
- Evaluate the cost of large offsets and behavior when data changes between pages.
- Verify that the adapter/query engine actually applies sort, offset, and rows as requested.

`offset` and `rows` define the result slice; `skip()` and `limit()` set them on `KeyValueQuery`. `findInRange()` is a concise choice when criteria are unnecessary, while `find(query, type)` supports combining filtering, sorting, and limits. By using deterministic sorting and checking adapter costs, the application can partition data into manageable batches.

## References

- [Spring Data KeyValue — `KeyValueQuery` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/query/KeyValueQuery.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Template API, querying and sorting](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — `QueryEngine` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngine.html)
