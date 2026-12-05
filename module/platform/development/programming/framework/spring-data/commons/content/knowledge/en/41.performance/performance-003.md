# Page with Count, Slice, and Window Based on Client Needs

## Objectives and Scope

Choosing a repository return type is a decision about both the data contract and performance. A client that needs "page 3 of 240 pages" differs from a client that only needs "load more," and both differ from a background process that needs to iterate sequentially through millions of records.

Spring Data Commons provides `Page`, `Slice`, `Window`, `Pageable`, and `ScrollPosition` to express these needs. The concrete execution belongs to the store module and backend in use.

After this lesson, you can:

- Choose `Page` when the client truly needs the total result count.
- Choose `Slice` when only the content and whether more data remains are needed.
- Distinguish offset scrolling from keyset scrolling using `Window`.
- Explain the impact of counts, offsets, sorting, indexes, and projections.
- Design HTTP contracts aligned with the chosen retrieval strategy.
- Identify what must be measured instead of inferring performance solely from abstraction names.

Repository examples use Spring Data JPA where the module supports the corresponding query methods and scrolling. Do not assume every store has the same capabilities simply because the result types live in Commons.

## 1. Start from the Client's Question

Before writing a repository method, identify what the client actually needs to know.

| Need | Information Actually Required | Direction to Consider |
|---|---|---|
| Admin table with total count and page count | Content, total elements, total pages | Page |
| List with only a next button | Content and hasNext | Slice |
| Feed or load-more from last read position | Content and continuation position | Window |
| Export or sequential traversal job | Bounded batches of data, continuation position | Window or a store-appropriate batch/scroll mechanism |
| Fetch only the first few results | Bounded list, no page metadata needed | Limit or an appropriate limiting method |
| Dashboard needing a total number | Standalone aggregate result | Dedicated count/aggregation query under its own contract |

Do not return `Page` by default for every endpoint just because it is familiar. If the UI does not display the total count and does not use the total page count, computing them may be unnecessary work.

Conversely, switching `Page` to `Slice` to avoid counting while still promising "page 3 of 240" leaves the contract unsupported.

## 2. Page: Returning Content Together with Total Metadata

`Page<T>` extends a data slice with metadata such as:

- Total number of elements matching the criteria.
- Total number of pages for the page size.
- Current page number, size, and content.
- Ability to navigate to the previous or next page.

Example:

```java
Page<OrderCard> page = orders.findByStatus(
        OrderStatus.CONFIRMED,
        PageRequest.of(
                0,
                50,
                Sort.by(
                        Sort.Order.desc("createdAt"),
                        Sort.Order.desc("id"))));
```

When the total count is required, the implementation typically must perform a count operation in addition to the data query.

Conceptual model:

```text
Data query:
    filter predicates
    sorting
    offset and limit

Total count query:
    count the entire set matching the filter predicates
```

### Not Every Page Always Runs Exactly Two Queries

The implementation can infer the total in certain cases, such as from an incomplete page where the returned data already suffices to determine the total. Therefore, do not treat "Page always equals two queries" as an invariant contract.

What matters is that `Page` requires providing the total count. The cost of satisfying that requirement depends on the situation and the store's strategy.

### Exact Total Under Which Conditions?

A correct count must reflect the same result set the client is paginating over.

If the query involves joins, `distinct`, grouping, or complex predicates, ensure the count does not inadvertently count intermediate rows instead of resulting entities.

In addition, the data query and the count query may observe different states if data changes and the read boundary does not provide the necessary consistency guarantee. The `Page` type does not automatically create a shared snapshot.

## 3. Why Can Count Dominate Response Time?

Suppose an endpoint returns the first 50 orders out of a very large matching dataset.

A good index can help the database quickly find 50 records in the requested order. However, the count still needs to determine the size of the entire matching set in whatever way the backend supports.

Costs may include:

- Traversing many index entries.
- Checking predicates not fully satisfied by the index.
- Reading additional data depending on the storage model and isolation level.
- Performing joins or deduplication.
- Waiting for resources when many requests run similar queries concurrently.

Not every count is slow. Counting over a small set, selective predicates, or a suitable index can be cheap enough. Decisions should be based on the actual workload.

Time can be decomposed analytically as:

```text
T_request =
    resource wait time
  + data query time
  + time to satisfy total count requirement
  + mapping
  + serialization and data transfer
```

This is an analytical model, not an assertion that components always execute sequentially or carry equal weight.

If counting takes most of the time and the client does not use the total, changing the result contract may help more than merely trimming a few columns from JSON.

## 4. Slice: Knowing More Data Exists Without Needing Total

`Slice<T>` provides content together with navigation information, notably `hasNext()`, without providing total elements or total pages.

Example:

```java
Slice<OrderCard> slice = orders.findAllByStatus(
        OrderStatus.CONFIRMED,
        PageRequest.of(
                0,
                50,
                Sort.by(
                        Sort.Order.desc("createdAt"),
                        Sort.Order.desc("id"))));
```

A common execution strategy is reading one more element than the requested size to determine whether subsequent data exists.

```text
Client wants 50 elements.
Backend may fetch up to 51.
Return 50 elements.
If a 51st element exists, hasNext is true.
```

This is an explanation of a common algorithm, not a requirement that every module use the exact same query style.

### Slice Avoids the Count Requirement, Not Automatically the Offset

In the example using `PageRequest`, page `p` has an offset equal to `p` multiplied by page size.

Switching from `Page` to `Slice` can eliminate the total-count requirement, yet a very deep page can still incur a high offset cost.

```text
Page at a deep page:
    data cost with offset
    plus cost to determine total when needed

Slice at a deep page:
    still pays data cost with offset
    no total required
```

If the primary issue is deep offset traversal, switching the return type alone may not solve the root cause.

### A Full Slice Does Not Guarantee Another Slice Exists

If the entire dataset has exactly 50 elements, the first slice has all 50, yet `hasNext()` must still be `false`.

Do not compute `hasNext = content.size() == pageSize` yourself in the service and ignore the metadata provided by the repository.

## 5. Offset Pagination: Convenient for Page Numbers, Watch the Depth

With 0-based page indexing:

```text
offset = pageIndex × pageSize
```

For example, page index 10000 and page size 50 yield an offset of 500000.

An execution plan may have to traverse or skip many entries before finding the group to return. Details depend on indexes, filter predicates, sorting, and the optimizer.

You should not interpret this as the backend always processing only 50 elements just because the client receives 50 elements.

Illustrative SQL using LIMIT/OFFSET syntax:

```sql
SELECT id, created_at, total
FROM sales_order
WHERE status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Actual syntax must match the database. The Spring Data module is responsible for translating queries and parameters for the store when the method supports that retrieval style.

Offset is suitable when:

- The client needs numeric page addressing.
- Depth has a reasonable bound.
- Data and queries are small or fast enough for the workload.
- Random access to pages is a genuine requirement.

There is no need to replace every offset query with keyset if measurements show current costs meet requirements.

## 6. Window: A Result Group Paired with a Continuation Position

`Window<T>` describes a group of results obtained from a scrolling operation. The caller can retrieve content, check whether more results remain, and obtain a position to continue.

Important difference from page-number thinking:

```text
Numeric pagination:
    give me page 100

Scrolling:
    continue after the previously read position
```

`Window` does not inherently carry a total element count and does not promise random access to arbitrary page numbers.

The continuation position is represented by `ScrollPosition`. Depending on module capabilities, it can use:

- Offset position.
- Keyset position.

Therefore, do not say "using Window means using keyset." `Window` is the result type; the position strategy decides how continuation works.

`Window` also does not imply a database cursor must remain open across multiple HTTP requests. Actual resource retention belongs to the implementation and query infrastructure.

## 7. Offset Window and Keyset Window Solve Different Problems

### Offset Position

Offset scrolling still identifies position by the number of elements passed.

It is useful for expressing window-based traversal, but it does not automatically eliminate large-offset costs in the backend.

### Keyset Position

Keyset scrolling continues based on the sort key values of the last read result, rather than simply saying "skip this many elements."

Given the order:

```text
createdAt DESC, id DESC
```

Suppose the last record of the current window has:

```text
createdAt = T
id = I
```

The continuation condition has the conceptual form:

```sql
SELECT id, created_at, total
FROM sales_order
WHERE status = :status
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND id < :last_id
       )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

Comparison operators must match each sort direction. When there are multiple keys or mixed ascending/descending directions, the continuation condition must reflect that exact order.

In modules supporting keyset scrolling, the framework builds the continuation predicate according to its contract. You do not need to rewrite the condition above manually just to use the scrolling API.

### Impact on Cost

When an appropriate index exists, the backend can seek directly to the key range needed to continue instead of scanning an ever-growing offset.

That is an optimization opportunity, not a guarantee that every keyset query is fast. If filter predicates or sorts do not match the index, the database can still do substantial work.

## 8. Repository Example with Three Different Contracts

Assume entity `SalesOrder` has the properties:

- `id`: Long, unique identifier.
- `status`: OrderStatus.
- `createdAt`: Instant, non-null.
- `total`: BigDecimal.

Projection for the list:

```java
import java.math.BigDecimal;
import java.time.Instant;

public interface OrderCard {

    Long getId();

    Instant getCreatedAt();

    BigDecimal getTotal();
}
```

Repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Window;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<SalesOrder, Long> {

    Page<OrderCard> findByStatus(
            OrderStatus status,
            Pageable pageable);

    Slice<OrderCard> findAllByStatus(
            OrderStatus status,
            Pageable pageable);

    Window<OrderCard>
            findFirst50ByStatusOrderByCreatedAtDescIdDesc(
                    OrderStatus status,
                    ScrollPosition position);
}
```

These snippets assume the project already has the corresponding entity, enum, mapping, and JPA infrastructure. They illustrate repository contracts, not a standalone runnable application.

Points to observe:

- `Page` and `Slice` accept `Pageable`.
- `Window` accepts `ScrollPosition`.
- The `Window` method bounds each read with `First50`.
- The `Window` sort is fixed so the continuation position has a clear meaning.
- The projection includes the properties used as sort keys.

Do not apply this scrolling signature to every query style or every store without checking support. That a module supports standard derived queries does not prove every custom query string, join, or projection supports scrolling.

## 9. Iterating with Keyset Window Without Collecting All Results

Sequential processing example in an application:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

public void processConfirmedOrders() {
    ScrollPosition position = ScrollPosition.keyset();

    while (true) {
        Window<OrderCard> window =
                orders.findFirst50ByStatusOrderByCreatedAtDescIdDesc(
                        OrderStatus.CONFIRMED,
                        position);

        if (window.isEmpty()) {
            break;
        }

        for (OrderCard order : window.getContent()) {
            processOne(order);
        }

        if (!window.hasNext()) {
            break;
        }

        position = window.positionAt(window.size() - 1);
    }
}
```

The snippet assumes `orders` is injected and `processOne` is already defined.

Key points:

1. Start from the initial keyset position.
2. Process a bounded group of results.
3. Obtain positions only from existing elements.
4. Obtain the position of the last processed element.
5. Continue while the window reports more data remains.

The continuation position is exclusive: it expresses moving past the element already read. Do not manually increment offsets or modify keys inside the position provided by the repository.

With offset scrolling, also distinguish an initial offset position from a position already pointing to a specific offset. Do not assume `ScrollPosition.offset()` and `ScrollPosition.offset(0)` carry the exact same starting semantics.

### Memory Limits and Transaction Lifetime

Reading 50 items at a time does not automatically guarantee the whole job keeps only 50 objects in memory.

The application can still grow memory if it:

- Appends every result into a shared list.
- Holds a persistence context open too long with many managed entities.
- Accumulates payloads or incomplete asynchronous tasks.
- Opens one very long transaction for the entire job.

If chunked processing is needed, design transactions, resource release, and checkpoints according to the store's capabilities. Small projections can reduce objects created, but do not replace processing lifecycle management.

## 10. Conditions for Keyset to Work Correctly

### 10.1. Sort Must Be Deterministic

Using only `createdAt DESC` can leave multiple records tied at the same timestamp.

Adding a unique key such as `id DESC` distinguishes positions:

```text
createdAt DESC, id DESC
```

Some implementations may append an identifier key to stabilize ordering. Stating the key explicitly in the contract helps readers understand it and helps design the matching index.

### 10.2. Sort Keys Must Be Retrievable

The framework needs the key values to construct the continuation position.

If using a projection, it must satisfy the module's requirements for sort and identifier fields. In the example, `OrderCard` has both `id` and `createdAt`.

Do not omit `createdAt` from a keyset query's projection just to save a few bytes and expect the framework to still have enough data to build the position.

After the repository has extracted the position, the HTTP layer can map content into a separate DTO per the public contract.

### 10.3. Null Values Must Be Considered Up Front

Keyset depends on comparing keys. Null values can make the continuation condition diverge from the ordering applied by the backend.

A clear choice in the example is ensuring `createdAt` and `id` are non-null, and using properties for which the module properly supports keyset.

Do not assume a null ordering hint will make every keyset query valid across every backend.

### 10.4. Mutable Keys Can Shift an Element's Position

If sorting by `lastModifiedAt` and the processing step modifies that very field, the record can move to a different spot in the ordering.

Keyset does not automatically prevent duplicate reads or skipped items in a dataset mutating that way.

For jobs needing to scan a well-defined set, a cutoff boundary, snapshot, or dedicated work-tracking mechanism may be needed. For instance, a `createdAt` cutoff only makes sense if timestamp assignment rules and data scope satisfy the job's assumptions.

## 11. Indexes Must Match Filter Predicates and Sorting

For a query filtering on `status` and sorting by `createdAt, id`, an index to evaluate could be:

```sql
CREATE INDEX idx_order_status_created_id
ON sales_order (status, created_at DESC, id DESC);
```

This is an index design example for backends supporting that syntax, not a copy-paste prescription for every database.

You must inspect the execution plan and workload to know:

- Is the `status` predicate used effectively?
- Does the backend avoid a large sort step?
- Does the keyset predicate seek to the right index range?
- Must many additional records be read to check other predicates?
- Does the index significantly increase write cost or storage size?

If the query is multi-tenant, the tenant must be in the enforced filter predicate. Index design must account for it, such as considering tenant before other suitable keys.

Do not mechanically add every sort combination as an index. Allowing clients free-form sorting over too many fields can leave no effective indexing strategy for all requests.

## 12. Projections Reduce Data, Not Automatically Other Costs

A list that only needs `id`, `createdAt`, and `total` does not necessarily have to load the entire aggregate and its relationships.

Projections or DTO queries can help reduce:

- Columns or fields to read, depending on the module.
- Data transferred from the backend.
- Object creation and mapping cost.
- Response size.

However:

- Not every projection achieves the same level of optimization.
- Projections with expressions or nested relationships can introduce extra processing.
- Count can still be expensive even when content is very small.
- Deep offset can still be expensive even when each row has only a few columns.
- Mapping or serialization may still access unexpected data.

Choose an appropriate data shape, then inspect the actual query. Do not use "returns a projection" as sufficient proof that an endpoint is optimized.

## 13. Designing Responses Around Data Actually Available

### Page for UIs with Total Count

```json
{
  "items": [],
  "page": 3,
  "size": 50,
  "totalElements": 12000,
  "totalPages": 240
}
```

The numbers above only illustrate response structure. In a real response, content and metadata must be consistent with query results.

### Slice for Next-Page Navigation

```json
{
  "items": [],
  "page": 3,
  "size": 50,
  "hasNext": true
}
```

Do not fabricate `totalElements` by taking the number of items read so far. That is not the total matching the criteria.

### Window for Cursor-Based Continuation

```json
{
  "items": [],
  "hasNext": true,
  "nextCursor": "opaque-token"
}
```

The empty arrays in the three examples are placeholders showing data shape, not complete query result examples. An actually empty `Window` should not be advertised as having a valid continuation cursor if the implementation provides no basis for it.

Applications should use DTOs or explicitly configured pagination models. Do not let clients depend on accidental serialization of an internal implementation.

## 14. Cursors Must Preserve Traversal Context

`ScrollPosition` is an internal abstraction; it is not necessarily a stable public token format.

A cursor design must specify:

- Which query or filter set the cursor belongs to.
- Sort and traversal direction.
- Continuation position.
- Relevant tenant or access scope.
- Token format version.
- Expiration lifetime if the application enforces an expiry policy.

If filters or sorts change while reusing an old cursor, results may no longer make sense. Reject the cursor or restart traversal according to the defined contract.

You can use a token referencing server-side state or a self-contained token with an integrity check. Plain Base64 merely encodes the representation; it does not prove the token has not been tampered with.

A cursor does not replace authorization. Each request must still enforce access and tenant predicates from a trusted context.

Do not assume a keyset cursor lets clients jump straight to "page 1000." Supporting that requires an additional design or accepting a different retrieval method.

## 15. Consistency When Data Changes

The three abstractions do not automatically turn multiple requests into a single snapshot:

| Scenario | What to Understand |
|---|---|
| `Page` fetching content and total | Can observe different points in time if transaction/isolation does not guarantee otherwise |
| Offset-based `Slice` | Inserts or deletes before the offset can shift items between requests |
| Keyset-based `Window` | Avoids dependency on skipped count, but records changing sort keys can still shift position |
| Job processing then saving checkpoint | Stopping between processing and checkpoint can cause reprocessing |
| Long-lived cursor | Filters, data, or access permissions may have changed |

For jobs that must resume after failure:

- Define whether the checkpoint represents the last read position or last successfully processed position.
- Design processing operations to tolerate retries when needed.
- Do not persist a checkpoint before required side effects have been durably recorded.
- Define how new or modified data during the job run should be handled.

`Window` provides a retrieval position. It does not automatically provide an exactly-once delivery policy for a job's side effects.

## 16. Can Total Count Be Decoupled from Each Data Load?

If the client needs a total count but does not need it recomputed on every load-more action, total count can be designed as separate information.

For example:

- One endpoint returns the list using `Slice` or `Window`.
- Another endpoint provides the count for the same filters.
- Count can be computed on demand, cached, or updated via an appropriate summary model.

The condition is that the contract must state clearly what the count means:

| Total Type | What Must Be Declared |
|---|---|
| Count at query time | Not guaranteed to stay synchronized with another list request |
| Cached count | May be stale according to cache policy |
| Estimated count | Must be distinguished from an exact total |
| Count of a specific snapshot | Requires a snapshot identification mechanism and matching lifecycle |

Do not put an estimated or stale number into `Page.getTotalElements()` and let clients interpret it as the exact total of the current query without an appropriate contract.

Cache keys must reflect filter conditions and access scope. Sharing counts across tenants is a correctness bug, not merely a performance inaccuracy.

## 17. Measuring Performance According to Client Behavior

A useful comparison should use the same representative data and workload.

Scenarios to observe:

- First page.
- Page at typical depth.
- Deepest allowed page.
- Very selective filter.
- Filter matching most of the dataset.
- Concurrent load.
- Data undergoing concurrent writes.

Metrics to examine may include:

| Metric | Helps Identify |
|---|---|
| Median and high-percentile latency | Typical experience and slow tail cases |
| Data query time | Filter, sort, offset, or keyset cost |
| Count time | Cost share of providing the total |
| Rows/entries backend must examine | Gap between returned data and actual work |
| Data throughput/volume | Impact of projection and page size |
| Application memory | Objects, persistence context, buffers, and result accumulation |
| Connection hold time | Pool pressure when many requests run concurrently |

Do not draw conclusions from a single run on a tiny fixture. Nor should you use query count as the sole metric: one expensive count can matter more than several small queries.

The examples in this lesson explain cost models; they do not represent measured benchmarks on a specific system.

## 18. Decision Tree and Practice Exercise

You can start with this sequence of questions:

```text
Does the client need an exact total?
    |
    +-- Yes: evaluate Page and count cost
    |
    +-- No:
          |
          +-- Needs page numbers and next via offset?
          |      -> evaluate Slice with depth limits
          |
          +-- Needs to continue past the last read position?
                 -> evaluate Window
                        |
                        +-- offset: still evaluate skip cost
                        |
                        +-- keyset: evaluate sort, keys, index
```

Practice exercise with a store supporting the required forms:

1. Write a `Page` query for a list requiring a total count.
2. Write a `Slice` query with the same predicates and sort for a client that only needs load-more.
3. Write a `Window` query with fixed sort and initial keyset position.
4. Prepare multiple records sharing the same `createdAt` to verify the secondary `id` key.
5. Traverse the entire static dataset and verify no duplicates and no missing items.
6. Observe the data query and count query when returning `Page`.
7. Compare first page, deep offset, and keyset continuation on representative data.
8. Design DTOs for each response type without fabricating metadata.
9. Describe what happens when data is inserted, deleted, or has its sort key modified between two reads.
10. Design a cursor that cannot be reused with a different filter or tenant.

The goal is to justify choices through client requirements and observed measurements, not merely the count of repository methods.

## 19. Key Things to Master

`Page` fits when the total is a required part of the contract. `Slice` drops the total requirement, though using it with `Pageable` can still incur offset cost. `Window` shifts the focus to continuation position, while deep traversal efficiency depends on whether offset or keyset is used together with the store's capabilities.

Keyset requires deterministic ordering, suitable keys, retrievable key data, and a corresponding index. It does not replace snapshots, authorization, or a job's retry/reprocessing policy.

Choose the abstraction from what the client actually needs, then measure the work the backend and application must perform to fulfill that contract.
