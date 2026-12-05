# Designing Application Pagination Contracts Without Hiding Query Costs

A pagination contract describes more than just a list and a page number. When promising an exact total count, allowing jumps to very deep pages, or returning entities with many associations, the application takes on additional query obligations. If every use case goes through one generic function returning `Page<T>`, those obligations easily get hidden behind a tidy interface that costs more than the actual need.

In the **Pagination** chapter of **SPRING_DATA_COMMONS**, this lesson moves from caller requirements to return types, parameters, metadata, and store execution capabilities. The goal is creating a clear contract for what the application provides while keeping count, offset, sort, mapping, and relationship-loading costs visible and measurable.

## 1. Start with What the Caller Actually Needs

Before choosing `Page`, answer:

1. Does the caller need the total result count and total page count?
2. Does the caller need to jump to an arbitrary page, or only move forward?
3. Does the data change while the user is browsing?
4. Which fields does each element need?
5. Which access shapes do the store and query type in use support?

| Need | Suitable starting contract | Obligations to keep visible |
| --- | --- | --- |
| Admin table needing total count and page count | `Page` per module capabilities | Has total metadata, may require a separate count |
| List with only a "Load more" button | `Slice` or a corresponding continuation contract | Needs to detect remaining results, does not need exact total |
| Feed continuing from a read marker | `Window`/cursor if supported by module | Manage position, sort, and continuation criteria |
| Export or processing large volumes of data | Traversal mechanism with checkpoint and appropriate consistency level | Not merely a large page size |
| Screen needing total only when user requests it | Separate content flow and total-fetching operation | Count is an intentionally invoked capability |

You do not need to expose SQL details in the user experience to make costs clear. The product contract should accurately state its capabilities: whether a total is available, whether page jumping or only continuation is supported, size limits, and data freshness. At the technical layer, those capabilities must connect to corresponding query mechanisms and execution observability.

## 2. A Pagination Request Has Multiple Cost Groups

It can be analyzed across the following components:

| Cost group | Examples |
| --- | --- |
| Finding and fetching content | Predicates, joins, indexes, data access |
| Positioning | Skipping deep offsets or building seek/keyset conditions |
| Sorting | Whether sort is supported by indexes or needs extra processing |
| Computing total | Count with exact filters, distinct, or grouping |
| Result mapping | Instantiating entities/projections, type conversion |
| Loading associations | Extra queries triggered when reading related properties |
| Transfer and serialization | Field count, element count, response payload size |

These are groups for analysis and measurement, not a formula forcing latencies to always add sequentially; some work may overlap depending on the stack.

A small page size directly limits only the content the contract intends to return. It does not automatically limit the number of rows scanned by the store, count cost, or association-loading round trips.

A twenty-element response can still be expensive if count processes a large set, offset sits very deep, or the mapper accesses relationships causing many extra queries.

## 3. Choose the Return Type Before Writing a Generic Abstraction

### 3.1. Page Carries Total-Count Obligations

`Page<T>` provides content, page position, and metadata like `totalElements`, `totalPages`. The module may need a separate count query or deduce the total in certain cases.

Do not claim every `Page` always generates exactly two queries. Yet also do not think omitting `getTotalElements()` in the caller avoids the count: choosing a query method returning `Page` already hands the infrastructure the obligation of producing total metadata per the implementation's strategy.

If ultimately only `page.getContent()` is taken to return a feed without a total, the application may have paid for unused information.

### 3.2. Slice Avoids Total Obligation, Still Must Determine Continuation

`Slice<T>` provides content and information such as `hasNext`, without a total count like `Page`. A common approach is fetching one extra element beyond the requested size to determine whether more follows.

With size equal to `20`, the backend may read extra to know if results remain and then return only twenty content elements. Do not equate "no count" with "only doing exactly twenty units of work".

If `Slice` is still accessed via offset, deep pages still incur positioning costs. Changing the return type does not automatically convert the query to keyset.

### 3.3. Window Ties to Scrolling, Requires Store Capabilities

`Window<T>` provides window content and continuation position. If the module supports keyset, continuation can be based on sort keys instead of skipping a large offset.

Even so, `Window` can involve offset scrolling or keyset scrolling depending on the actual mechanism. Do not infer from the type name that the backend uses a server-side cursor, avoids all deep-access costs, or creates a snapshot.

You cannot convert every `Page`-returning method to `Window` simply by changing the return type. Parameters, limits, query sources, sorting, and mapping must be combinations supported by the module.

## 4. Publish Two Response Shapes Instead of Hiding Total in One List

Example of a page-numbered API, `0`-based page index, with an exact total per the executed query:

```json
{
  "items": [
    { "id": 842 },
    { "id": 841 }
  ],
  "page": 0,
  "size": 2,
  "returned": 2,
  "totalElements": 137,
  "totalPages": 69,
  "hasNext": true
}
```

A cursor-based continuation API can expose:

```json
{
  "items": [
    { "id": 842 },
    { "id": 841 }
  ],
  "limit": 2,
  "returned": 2,
  "hasNext": true,
  "nextCursor": "opaque-cursor-token"
}
```

The token in the example merely illustrates an application-defined value, not a default format of `ScrollPosition`.

In the second contract, there is no total field. Do not populate `totalElements: 0` to express "total not computed", because zero asserts a different fact: the entire set has no results.

You can design a shared DTO with an explicit total status, but it must distinguish at least "provided" from "not provided". Do not let a default value obscure whether count ran, did not run, or failed.

### Estimated Totals and Stale Totals Need Separate Names

If the product accepts estimates or cached counts, expose their exact nature, such as a dedicated estimate field or observation timestamp. Do not put an approximate number into the same "exact total" contract and then treat mismatched numbers as random pagination bugs.

This is an additional design choice, not a capability every repository provides automatically.

## 5. Specify Input and Navigation Rules

A pagination contract should clearly specify:

| Component | Decision to publish |
| --- | --- |
| Page index | `0`-based or `1`-based at the API boundary |
| Size | Default, accepted range, and handling when exceeding limits |
| Sort | Valid choices and default ordering |
| Continuation point | Page index, offset, or cursor |
| Past end of data | Return empty content, redirect, or report per contract |
| Changing filter/sort | Restart traversal or apply another defined behavior |

For example, an application chooses size from `1` to `100`. This is the application's product/engineering policy, not a fixed Commons ceiling.

If choosing to reject oversized requests, reject per the contract. If choosing to clamp size down to the limit, the response must tell the caller the actual applied size instead of keeping metadata inconsistent with the query.

`PageRequest` uses `0`-based indexing and offset equals page index times page size. If the API uses `1`-based page numbers, convert at a chosen boundary and do not subtract again in the service when the web resolver already handled it.

A deep-offset access limit should also be set according to application capacity and requirements. The contract should not promise jumping to any arbitrary page when the store or query budget cannot support it.

## 6. Deterministic Sort Is Part of the Continuation Contract

Suppose domain `PurchaseOrder` has properties `id`, `tenantId`, `status`, `createdAt`, `total`. `id` is unique and `createdAt` is non-null in stored data.

Default sort example:

```java
import org.springframework.data.domain.Sort;

Sort newest = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));
```

The `id` key disambiguates orders sharing the same timestamp. A list sorted only by `createdAt` does not fully specify the order within tied groups.

You can expose business options and map them at the application layer:

| Option | Internal key set |
| --- | --- |
| Newest | `createdAt DESC, id DESC` |
| Oldest | `createdAt ASC, id ASC` |
| Highest value | `total DESC, id DESC` |

Sorting by a computed expression or a property poorly served by indexes can have a different cost than the default sort. Accepted sort options must align with query shapes supported by the module/store, not merely whether callers can send a field name.

A traversal's cursor must be used with the matching filters, tenant, and key set. Changing sort or filters should start a new traversal per the chosen contract.

## 7. Example Separating Page and Slice at the Repository

The example below uses **Spring Data JPA** with appropriately configured entity, mapping, and infrastructure. DTO projections must be supported by the module and have a constructor matching the selected properties.

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderSummary(
        Long id,
        Instant createdAt,
        BigDecimal total) {
}
```

`OrderStatus` is a business enum, such as `NEW`, `PAID`, `CANCELLED`.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Page<OrderSummary> findPageByTenantIdAndStatus(
            String tenantId,
            OrderStatus status,
            Pageable pageable);

    Slice<OrderSummary> findSliceByTenantIdAndStatus(
            String tenantId,
            OrderStatus status,
            Pageable pageable);
}
```

`Page` and `Slice` before `By` serve as subject descriptions in the two illustrative names; the return type and module implementation govern the result metadata.

Having two methods allows use cases to choose a contract with a total or one with continuation only. There is no need to always call the `Page`-returning method and strip the total field from the response.

Request creation example:

```java
Pageable request = PageRequest.of(0, 20, newest);
```

`Pageable` already contains size and sort. Do not add a separate `Sort` alongside a `Pageable` parameter for duplicate control in standard signatures.

Projections are used to narrow the data shape the caller needs. They do not guarantee the query has no joins, no count, or no mapping cost; those aspects still must be observed on actual queries.

## 8. Application DTOs Preserve Metadata Matching the Choice

A page-numbered response can be expressed with a Java record:

```java
import java.util.List;

public record NumberedResult<T>(
        List<T> items,
        int page,
        int size,
        int returned,
        long totalElements,
        int totalPages,
        boolean hasNext) {
}

public record SliceResult<T>(
        List<T> items,
        int page,
        int size,
        int returned,
        boolean hasNext) {
}
```

These are independent declarations for each type, shown together for comparison; when placing them in Java source, organize files/packages per Java rules.

Use case needing total:

```java
Page<OrderSummary> result = repository.findPageByTenantIdAndStatus(
        tenantId, status, request);

return new NumberedResult<>(
        result.getContent(),
        result.getNumber(),
        result.getSize(),
        result.getNumberOfElements(),
        result.getTotalElements(),
        result.getTotalPages(),
        result.hasNext());
```

Use case needing only continuation:

```java
Slice<OrderSummary> result = repository.findSliceByTenantIdAndStatus(
        tenantId, status, request);

return new SliceResult<>(
        result.getContent(),
        result.getNumber(),
        result.getSize(),
        result.getNumberOfElements(),
        result.hasNext());
```

Dedicated DTOs help the application control committed fields without forcing callers to depend on the entire implementation of a Spring Data container.

Neither example creates a shared transaction across page reads. Nor do they define a cursor protocol; if using `Window`, another adapter is needed for continuation positions and verified scrolling capabilities.

## 9. Do Not Build a Generic Abstraction Forcing Every Consumer to Count

An overly generic interface like:

```java
Page<T> search(Criteria criteria, Pageable pageable);
```

may make sense if every consumer genuinely needs the total. However, if the same interface serves feeds, exports, and admin tables, it imposes count obligations on vastly different use cases.

You can organize capabilities at the query service layer by need:

- Find a page with total for numbered tables.
- Fetch the next slice without total for load-more lists.
- Traverse by position for jobs or feeds where the store supports scrolling.
- Compute total separately when the product explicitly requires it.

You do not necessarily need lots of interfaces for a small feature. What matters is that names, return types, and execution paths help maintainers tell where a total is required and where only data is requested.

If a store lacks a capability, the adapter should not secretly load all data to emulate it and present it as a cheap paginated query. Choose an implementation with suitable cost or publish the use case's capability limits.

## 10. Count Is a Query with Its Own Semantics and Budget

### 10.1. Count Must Be Equivalent to Content

If content filters by tenant, status, and business rules, total must count that exact set. Do not call a repository-wide `count()` as the total for a filtered page.

With joins, grouping, and distinct, define the counting unit: root entity, line item, or result group. A fast count that counts the wrong unit breaks the contract.

In Spring Data JPA, complex declared queries may require a separate `countQuery`. Being able to derive a count query does not mean every JPQL or native SQL query gets an accurate and cheap count automatically.

### 10.2. Fetching Total Separately Can Be a Dedicated Feature

If users rarely need the total, you can design an independent total-fetching operation or an explicit request mode. When doing so, define these conditions:

- Same filters and data scope as the observed content.
- Point in time and freshness that the total represents.
- How to respond when count cannot be executed.
- Whether caching or estimation is permitted, and how that property is disclosed.

A total fetched separately afterward is not automatically the total of the snapshot that an earlier list read. Do not combine two numbers separated in time and promise unimplemented consistency.

### 10.3. Cached Totals Must Keep the Right Contract

Caching count under the wrong tenant or missing a filter can return wrong metadata even when the content query is accurate. Stale caches must also be understood as lagged data, not a free way to get instant exact counts.

If the application uses stale numbers to aid display, the contract should state the freshness provided. Do not use inconsistency between content and total to quietly mask a broken count query.

## 11. Seeing Costs Behind Entities and Projections

### 11.1. Many Queries Can Fire After the Repository Returns

A method fetching a `Page` of entities may finish, yet the DTO mapper or serialization touches related associations. Depending on mapping and fetch strategy, this can trigger many additional queries.

Therefore, counting statements only during repository method execution may not reflect the endpoint's full cost. Examine the entire response construction performed by the use case.

Projections can help reduce fetched fields when supported by the query/module. However, nested projections or selecting association fields may still require joins and extra work; do not treat DTO names as sufficient proof of performance.

### 11.2. Fetch Joins Are Not a Cure-All for Pagination

A one-to-many association join can create multiple intermediate rows for one root entity. Combining fetch, distinct, limit, and count must be evaluated against the JPA provider, query shape, and version in use.

Do not swap an extra-query issue for a complex fetch query and assume page size, entity count, and total count remain accurate. The result contract must be verified alongside actual SQL / store operations.

### 11.3. Do Not Post-Filter a Page and Publish Another Set's Total

If a service fetches twenty entities and drops fifteen due to a business rule, the response has five elements while total may still count the original set. A page completely emptied by post-filtering also does not prove the whole query has no data.

If the condition belongs to the pagination filter, move it into the appropriate query mechanism. If intentionally post-filtering, publish the exact unit and metadata semantics; do not fabricate a new total from current page content alone.

## 12. Deep Offsets, Cursors, and Navigation Capabilities

A contract allowing jumps to page `50000` with size `20` can require offset `1000000`. Even though the response has only twenty elements, the store may have to process large amounts of data to reach that position.

If the application needs arbitrary page jumping, this cost must be accounted for in design and measurement. If the product only needs forward progression, cursor/keyset may fit better when supported by the module.

Switching to cursors also changes product capabilities:

| Navigation | Information required | Limits to understand |
| --- | --- | --- |
| Jump to arbitrary page index | Page index, size, sort | Can hit deep offsets and needs total if displaying page numbers |
| Advance by cursor | Valid token plus filters/sort | Does not inherently support jumping to an arbitrary numbered page |
| Job traversal with checkpoint | Position and recovery policy | Must handle errors, data updates, and replayability |

A cursor is not an encoded version of an offset number across all implementations. Nor does every cursor deliver keyset benefits. Confirm the algorithm behind the adapter.

If using keyset with projections, results must include the keys needed to extract position per module requirements. Old tokens should not be reused for a different sort or tenant scope.

## 13. Disclosing the Consistency Level the Application Actually Provides

A total computed accurately by predicate at count time does not mean content and total belong to the same snapshot. Inserts/deletes/updates between reads can make subsequent pages duplicate, skip, or turn empty.

Needs vary across levels:

- Interactive lists may accept fresh data per request.
- A report may require a fixed point in time or snapshot.
- A processing job needs checkpoints and idempotency policies to resume after errors.

Full sorting resolves ordering among equal values. Keyset helps resume from a marker. Transactions or snapshot mechanisms partially address the data-version problem per store capabilities. Do not use any single mechanism to promise what all of them together provide.

If the last page disappears after deletions, the application can redirect per policy or return empty content with current metadata. Do not replace an out-of-range page having a positive total with `Page.empty(...)`, because that factory declares a zero total.

## 14. Errors and Degradation Must Not Masquerade as Empty Results

A failed count, a failed content query, and zero matching entities are three distinct states. A pattern catching all exceptions and returning a zero-total page makes the contract look successful when data was not properly read.

If the product allows returning content when the total is temporarily unavailable, design that capability explicitly in the DTO and execution path. It is no longer the same always-exact-total promise of a normal `Page`.

A backend technical limit, such as rejecting overly deep access, also differs from an offset lying beyond the last entity of a successfully executed query.

For empty states:

| State | Metadata to express |
| --- | --- |
| Entire filter has no results | Total zero if that fact is known |
| Page too far yet set still has data | Empty content with determined total or out-of-range policy |
| Total not requested | Do not expose a dummy number as total |
| Unable to execute query | Designed error path or degraded state |

## 15. Verify Capabilities by Module and Query Type

Do not just check the store name; verify the actual combination:

| Combination | What to confirm |
| --- | --- |
| JPA derived Page/Slice | Predicates, projections, count, sort, and paging resolve properly |
| Declared JPQL/SQL native | How sort/limit apply, count query, and mapping |
| JPA scrolling | Supported version set, query types, ScrollPosition types, and sort keys |
| Document store or search engine | Continuation API, deep-access limits, count and sort semantics |
| JDBC vs. R2DBC | Distinguish sync and reactive; do not infer wrapper support from sharing SQL |
| Reactive repository | Supported publisher signatures; `Mono<Page<T>>` does not exist just because Commons defines Page |
| Custom fragment | Implementation actually satisfies promised metadata and access budget |

Commons provides the shared foundation. It does not automatically turn SQL into a document query, turn a publisher into a total count, or create cursors for every query source.

An adapter can help the application layer keep a consistent DTO shape, but must not hide meaningful backend limits. When a capability cannot be delivered at an acceptable cost, adjust the contract before building an expensive emulation layer.

## 16. Measuring and Testing Both Contract and Cost

### 16.1. Useful Metrics

Depending on use case and store, you can observe:

- Content fetch latency and count latency if applicable.
- Number of data-access round trips across the entire response-building flow.
- Content size, field count, and returned data volume.
- Cost across different offset regions, not just the first page.
- Sort and index behavior via query plans or backend diagnostics.
- Association-loading count triggered during mapper/serialization if any.

There is no need to expose these details in product flows if they do not help users decide. They must be visible where development and operations teams can evaluate the obligations the contract created.

### 16.2. Testing Results

Cases worth distinguishing:

| Case | Evidence needed |
| --- | --- |
| First, middle, last page | Content and metadata accurate |
| Total divisible by size | `hasNext` not mis-inferred from content size |
| No results vs. out-of-bounds page | Preserves the difference in total |
| Multiple entities sharing primary sort key | Tie-breaker ordering accurate |
| Tenant/status filters | Content and count count the exact same set |
| DTO projection | Contains needed fields and proper mapping |
| Changing size/sort/filter | New position obeys API policy |

### 16.3. Testing Data-Access Obligations

If a feed contract does not need total, prove that path does not run a count only to discard the result. If an admin contract has total, verify count matches the content predicate.

When wanting to observe the count path, fixtures must be large enough so the implementation does not always deduce total from a short first page. Do not assert that every `Page` always runs exactly two queries, because valid branches may skip count.

Nor should you only assert query count at the repository and ignore the response-building mapper. Meaningful measurement must cover the committed usage path while separating fixture-setup queries from the work being evaluated.

When evaluating deep offsets or keyset, use data and execution plans representative of the target backend. A few-row test in a substitute store does not prove performance budgets on production data.

## 17. Design Exercises

### Exercise 1: One Abstraction for Three Screens

A function `search(...)` always returns `Page<OrderSummary>` and is used for an admin table, a load-more feed, and a five-latest-orders widget.

**Analysis:** The table may need `Page`, the feed may only need `Slice`/`Window`, and the widget may only need a limited list. Identify each obligation before unifying abstractions. One shared return type does not mean callers share the same count need.

### Exercise 2: Total Zero or Not Computed?

A feed has two elements and `hasNext = true`, yet the DTO defaults `totalElements = 0` because count did not run.

**Analysis:** Metadata contradicts itself. The contract should omit the total field or explicitly express that total is not provided, instead of using zero with a different meaning.

### Exercise 3: Small Size Yet Slow Endpoint

Each page only has twenty orders. Observations show the join count takes most of the time, and the mapper loads additional associations per order.

**Analysis:** Speeding up the content query alone is not enough. Check whether callers actually need total, whether count uses the right unit, and whether the mapper triggers extra queries. Choosing a projection/fetch strategy must go alongside keeping accurate page semantics.

### Exercise 4: Can Cursors Replace Every Page Index?

A product switches to cursors yet still promises users direct jumps to any arbitrary page number without a prior marker.

**Analysis:** Either design another capability to fulfill that promise or adjust the navigation flow. Continuation cursors do not automatically address every numbered page.

### Exercise 5: Count Failed Yet Content Is Available

The application wants to still return data when count fails.

**Analysis:** This is a degraded-mode contract decision. Distinguish an unavailable total from a zero total, and decide how callers handle it. Do not return a successful `Page` with a fake total just to keep the same data type.

## 18. Key Takeaways

- Pagination contracts start from caller requirements on total counts, navigation, returned data, and consistency level.
- `Page` adds total metadata obligations; omitting the total field in the response does not automatically remove incurred cost.
- `Slice`, `Window`, and bounded lists can fit other needs better, provided they are within the module/store's actual capabilities.
- Offset, count, sort, mapping, and association loading are separate cost groups that must be observed across the entire use case.
- Metadata must distinguish zero total, unprovided total, out-of-range page, and query error.
- Good abstractions help engineering teams see chosen obligations, keep APIs clear, and avoid emulating an expensive capability behind a seemingly simple signature.
