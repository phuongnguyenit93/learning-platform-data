# OrderBy, First, Top, and Limiting Results

The requirement "get the three newest orders" contains three decisions: which orders are in the search scope, which order counts as newest, and at most how many results to return. In Spring Data derived method names, the predicate after `By` describes the condition, `OrderBy` describes static ordering, and `First` or `Top` describes the result count limit.

This lesson belongs to the **Method Name Derivation** chapter of **SPRING_DATA_COMMONS**. The goal is to write methods that retrieve top results with clear semantics, combine properly with sorting and pagination, and avoid extrapolating from shared abstractions to capabilities unsupported by the storage module.

## 1. Separating Condition, Order, and Limit

Consider the method name:

```java
findTop3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc
```

It can be read in three parts:

```text
findTop3
    Retrieve at most 3 results

ByTenantIdAndStatus
    Only retrieve orders belonging to the passed tenant and status

OrderByCreatedAtDescIdDesc
    Sort by createdAt descending, then id descending
```

| Component | Question Answered | What It Does Not Decide |
| --- | --- | --- |
| Predicate after `By` | Which entities are eligible? | Does not define return order |
| `OrderBy` | By which criteria are entities ordered? | Does not limit result count |
| `First` or `Top` | At most how many results are taken? | Does not define "newest," "highest," or "best" |
| Return type | Does the caller receive one value, a collection, or pagination metadata? | Does not replace query conditions and ordering |

The conceptual model is:

```text
Filter to the right scope
      |
      v
Sort by the chosen keys
      |
      v
Take at most N results
      |
      v
Map to the method's return type
```

This is the semantic model. The data store may execute it using indexes, sorting, server-side limits, or other strategies. Commons does not mandate a single execution plan or SQL syntax.

## 2. Model Used in Examples

The main synchronous repository examples use **Spring Data JPA** with a fully mapped `PurchaseOrder` entity. Signatures use Commons abstractions such as `Repository`, `Sort`, `Pageable`, and `Page`; persistence configuration and detailed mapping are omitted.

| Java Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique order identifier |
| `tenantId` | `String` | Organization scope owning the order |
| `status` | `OrderStatus` | Business status |
| `createdAt` | `Instant` | Creation timestamp, assumed non-null |
| `total` | `BigDecimal` | Total amount, assumed non-null |

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

Names in derived queries and property names passed to `Sort` are the Java property names recognized by the mapping model. The examples use `createdAt`, not automatically switching to SQL column name `created_at`.

When using MongoDB, JDBC, R2DBC, or another data store, cross-check derivation support, return types, and limiting mechanisms for that module. Having the shared parser recognize a name structure does not mean every data store executes that structure the same way.

## 3. OrderBy: Static Sorting in the Method Name

### 3.1. Single Sort Key

```java
List<PurchaseOrder> findByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId,
        OrderStatus status);
```

This method selects orders for the given tenant and status, then sorts `createdAt` descending. Orders with larger creation timestamps appear first.

`Asc` is ascending; `Desc` is descending. For time properties:

- `CreatedAtAsc`: older orders appear first.
- `CreatedAtDesc`: newer orders appear first.

If no direction is specified, the sort part is parsed with ascending direction by default. In business method names, writing `Asc` or `Desc` explicitly usually lets readers see the intent immediately.

`OrderBy` alone creates no limit. The method above can still return a very large list if many orders match the condition.

### 3.2. Multiple Sort Keys

```java
List<PurchaseOrder> findByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId,
        OrderStatus status);
```

The priority order is:

1. Compare `createdAt` descending.
2. If two orders share the same `createdAt`, compare `id` descending.

Sort keys are concatenated one after another following `OrderBy`; do not use `And` as when joining predicates.

```text
Intended form:  OrderByCreatedAtDescIdDesc

Filter part:    TenantIdAndStatus
Sort part:      CreatedAtDesc + IdDesc
```

If you want higher total amount first, and when totals tie, older orders first, you can express:

```java
List<PurchaseOrder> findByTenantIdAndStatusOrderByTotalDescCreatedAtAscIdAsc(
        String tenantId,
        OrderStatus status);
```

Earlier keys always take higher priority than later keys. Placing `IdDesc` after `CreatedAtDesc` does not re-sort the whole result set solely by `id`.

### 3.3. Secondary Key Resolves Ties

If you sort only by `createdAt`, two orders with the same timestamp have no relative order fully determined by the query request. The database engine may return them in different orders across executions.

Adding a unique identifier as the final key makes the order fully deterministic over an unchanged dataset. Assuming `id` is unique, `createdAt DESC, id DESC` leaves no case where two distinct entities tie across the entire key tuple.

However, a larger identifier does not by itself prove an order was committed later, is more important, or is newer under every business definition. Here `id` is purely a tie-breaker when `createdAt` values match.

## 4. First and Top: Limiting the Result Count

### 4.1. Two Keywords That Can Be Used Interchangeably

In derivation mechanisms supporting these keywords, `First` and `Top` express the same kind of limit:

```java
List<PurchaseOrder> findTop3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId, OrderStatus status);

List<PurchaseOrder> findFirst3ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId, OrderStatus status);
```

These two signatures are illustrative options equivalent in limiting intent. There is no general rule that `First` sorts ascending while `Top` sorts descending. Sort direction comes from `OrderBy` or a supported sorting mechanism.

The number after the keyword is the maximum count, not an ordinal index of a single row:

```text
Top3    -> at most the first three results
First3  -> at most the first three results
```

`First3` does not mean retrieving only the result at the third position.

### 4.2. Omitting the Number Defaults the Limit to One

```java
Optional<PurchaseOrder> findFirstByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId, OrderStatus status);

Optional<PurchaseOrder> findTopByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId, OrderStatus status);
```

Both methods express finding at most one order, prioritizing the greatest creation timestamp and then the greatest identifier.

If no matching order exists, with a module-supported `Optional` signature, the result is `Optional.empty()`. If multiple orders match the predicate, the limit of one is applied to pick according to the declared order; this does not require the predicate to match at most one entity.

That differs from a method returning `Optional<PurchaseOrder>` **without a limit**, such as `findByTenantIdAndStatus(...)`: if multiple entities match while the contract accepts only one, it can raise an incorrect result count error.

### 4.3. At Most N Does Not Mean Always Exactly N

With `Top3`:

| Matching Entity Count | Maximum Elements in Result List |
| --- | --- |
| `0` | `0` |
| `1` | `1` |
| `2` | `2` |
| `3` | `3` |
| `100` | `3` |

The framework does not fabricate entities to fill the list. For a simple dataset and valid query, callers should be prepared for any size from `0` up to the limit.

### 4.4. Without Sorting, "First" Has No Defined Criterion

```java
Optional<PurchaseOrder> findFirstByTenantIdAndStatus(
        String tenantId, OrderStatus status);
```

This name specifies a limit without defining a business order. Do not assume it fetches the newest order, oldest order, smallest `id`, or first-inserted order.

If the application merely needs any matching entity, that may be acceptable. If it wants the "newest order," add an explicit criterion such as `OrderByCreatedAtDescIdDesc`.

## 5. Reading Results on a Concrete Dataset

Suppose we have the following orders, with timestamps on the same day in UTC:

| id | tenantId | status | createdAt | total |
| --- | --- | --- | --- | --- |
| `107` | `tenant-a` | `PAID` | `2026-11-20T10:05:00Z` | `120` |
| `106` | `tenant-a` | `PAID` | `2026-11-20T10:05:00Z` | `300` |
| `105` | `tenant-a` | `PAID` | `2026-11-20T10:00:00Z` | `200` |
| `104` | `tenant-a` | `PAID` | `2026-11-20T09:55:00Z` | `500` |
| `103` | `tenant-a` | `PAID` | `2026-11-20T09:55:00Z` | `100` |
| `102` | `tenant-a` | `NEW` | `2026-11-20T10:10:00Z` | `600` |
| `101` | `tenant-b` | `PAID` | `2026-11-20T10:20:00Z` | `700` |

With arguments `tenant-a` and `PAID`:

| Order and Limit | Expected IDs |
| --- | --- |
| `Top3 ... OrderByCreatedAtDescIdDesc` | `107, 106, 105` |
| `First ... OrderByCreatedAtAscIdAsc` | `103` |
| `Top3 ... OrderByTotalDescIdDesc` | `104, 106, 105` |
| No limit, `OrderByCreatedAtDescIdDesc` | `107, 106, 105, 104, 103` |

Order `102` is not selected despite being newer because its status does not match. Order `101` is not selected despite being both newer and higher in total because its tenant does not match. Limits must always be understood together with the query predicate, not as taking the top of all data and filtering out-of-scope entities in Java afterward.

Also clarify what "top" means: here `total` simply orders by the amount on each order. It does not convert currencies, aggregate revenue per customer, or pick top items per group.

## 6. The Return Type Must Match Both Limit and Need

### 6.1. Single Optional Result

```java
Optional<PurchaseOrder> findFirstByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId, OrderStatus status);
```

Appropriate when the caller wants zero or one newest order. No need to return a `List` and force every caller to check the first element if the contract is truly a single optional result.

### 6.2. Bounded List

```java
List<PurchaseOrder> findTop5ByTenantIdAndStatusOrderByCreatedAtDescIdDesc(
        String tenantId, OrderStatus status);
```

Fits a widget showing up to five newest orders. A list does not include the total count of matching orders or whether more results exist.

`Top5` does not turn `Optional<PurchaseOrder>` into a container holding five entities. If a method can return multiple entities, pick a multi-element return type supported by the module.

### 6.3. Projections Remain a Separate Mapping Contract

Projections can be used instead of entities if supported by the module and query. The limit remains a limit on the query results, while the projection determines the shape of data the caller receives.

Do not assume a projection containing a nested collection will limit each child collection to N elements merely because the outer method has `TopN`. What unit gets limited and how relationships are loaded must be checked against the actual query and mapping.

Similarly, `Distinct` addresses duplicate results per query semantics; it does not replace ordering or automatically become per-group ranking.

## 7. Dynamic Sort: Fixed Limit, Order Chosen at Call Time

If the result count is fixed while ranking criteria vary, `Sort` can be used in supporting modules:

```java
import java.util.List;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    List<PurchaseOrder> findTop3ByTenantIdAndStatus(
            String tenantId,
            OrderStatus status,
            Sort sort);
}
```

Example retrieving the three orders with the highest totals:

```java
Sort ranking = Sort.by(Sort.Direction.DESC, "total")
        .and(Sort.by(Sort.Direction.DESC, "id"));

List<PurchaseOrder> orders = repository.findTop3ByTenantIdAndStatus(
        "tenant-a", OrderStatus.PAID, ranking);
```

Here `Sort` is a special parameter, not a value for a condition after `By`. The count remains fixed by `Top3`, while ordering is determined by the argument.

### 7.1. Dynamic Sort Should Not Be Assumed to Override Static OrderBy Completely

With Spring Data JPA derived queries, static ordering can be combined with dynamic ordering, where static keys precede dynamic keys. Therefore, do not hard-code `OrderByCreatedAtDesc` and expect passing `Sort.by("total")` to switch the primary sort priority to `total`.

If the caller needs to choose the entire sort order, a method without static `OrderBy` like the example above is usually clearer. If combining intentionally, define priority explicitly and test cases where both key sets share properties.

This behavior must be checked per module; do not infer a universal override policy merely because both the method name and signature carry sort information.

### 7.2. Property Names and Sort Directions Must Be Controlled at the Application Layer

An API might let users choose "newest" or "highest value." The application layer should map those choices to predefined key sets, such as:

| Choice | Internal Sort |
| --- | --- |
| Newest | `createdAt DESC, id DESC` |
| Oldest | `createdAt ASC, id ASC` |
| Highest value | `total DESC, id DESC` |

There is no need to expose physical column names to external callers or let them pass arbitrary SQL snippets. `Sort` operates on the model's property contract, not as a raw query-syntax injection point.

## 8. Dynamic Limit: When the Count Is Not Fixed in the Name

If your Commons version and module support the `Limit` parameter, you can specify the count at call time instead of creating multiple `Top3`, `Top5`, `Top10` methods.

```java
import java.util.List;
import org.springframework.data.domain.Limit;
import org.springframework.data.domain.Sort;

List<PurchaseOrder> findByTenantIdAndStatus(
        String tenantId,
        OrderStatus status,
        Sort sort,
        Limit limit);
```

Example:

```java
Sort ranking = Sort.by(Sort.Direction.DESC, "createdAt")
        .and(Sort.by(Sort.Direction.DESC, "id"));

List<PurchaseOrder> latest = repository.findByTenantIdAndStatus(
        tenantId,
        OrderStatus.PAID,
        ranking,
        Limit.of(5));
```

This capability must be verified against your actual dependency versions and module, not assumed to mean every Spring Data repository already supports the same signature.

Points to keep clear:

- Choose either `First`/`Top` or `Limit` as the limiting mechanism for a method; do not mix a limit keyword in the name with a `Limit` parameter.
- `Limit` carries no offset or page total metadata.
- If the module supports `Limit.unlimited()`, that value expresses no limit under the corresponding mechanism; choose a bound appropriate to the application contract.
- When accepting a count externally, the application layer should validate the range per product requirements, e.g., `1` to `100`, rather than assuming every number is appropriate.

A very large dynamic limit can still cause heavy data loading. Being able to pass N does not replace designing an API with sensible result sizes.

## 9. Distinguishing Result Limiting from Pagination

### 9.1. TopN Does Not Carry Page Information

`List<PurchaseOrder>` with `Top3` only gives the caller a list of at most three orders. From a list containing three elements, the caller cannot tell whether a fourth order exists or how many total orders exist.

If only two elements appear on a simple query set, you can tell the observed result did not reach the limit. Yet the list contract still does not become a framework-provided `Page` with `totalElements` or a `Slice` with `hasNext`.

### 9.2. Pageable Describes a Paged Access Window

A standard paginated method needs no `Top`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<PurchaseOrder> findByTenantIdAndStatus(
        String tenantId,
        OrderStatus status,
        Pageable pageable);
```

Call example:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort order = Sort.by(Sort.Direction.DESC, "createdAt")
        .and(Sort.by(Sort.Direction.DESC, "id"));

Page<PurchaseOrder> page = repository.findByTenantIdAndStatus(
        "tenant-a",
        OrderStatus.PAID,
        PageRequest.of(0, 3, order));
```

Page indices start at `0`. With the unchanged illustrative dataset, the first page contains `107, 106, 105`, and the matching total is `5`.

`Page` may need an extra count query to determine the total. The framework can also infer the total in some cases, so there is no guarantee every `Page` fetch runs exactly two queries.

If you only need to know whether a next slice exists without a total count, a module supporting `Slice` can use a signature like:

```java
Slice<PurchaseOrder> findSliceByTenantIdAndStatus(
        String tenantId,
        OrderStatus status,
        Pageable pageable);
```

`Slice` typically fetches one extra element to detect whether more results remain; it does not provide a total count like `Page`. The word `Slice` before `By` in the example name is descriptive subject text, while the return type is the actual result contract the module must support.

### 9.3. Do Not Stack Special Parameters with Overlapping Roles

`Pageable` already contains sorting and page size. Do not design a single method accepting simultaneously:

```text
Pageable + Sort
Pageable + Limit
```

Those combinations duplicate roles and are not valid signatures for the corresponding standard query mechanisms. Put sorting inside `Pageable`; use page size for pagination, or use `Sort` with `Limit` on a bounded method supported by the module.

### 9.4. Top Combined with Pageable Must Be Understood per Module

Some modules support combining `Top`/`First` keywords with `Pageable`. In that case, both the overall query limit and page information participate in fetching results. Do not assume the two numbers are simply treated as `min`, or that `totalElements` is guaranteed to be the total of the entire unbounded dataset.

If you truly need to combine them, verify the limit, offset, and page metadata semantics of your module/version across first, middle, and last pages. When the requirement is simply "page two, size three," a method without `Top` as shown above is usually a cleaner contract.

When the requirement is "five newest orders for a widget," a `Top5` method returning a list is usually sufficient and avoids unnecessary total counting.

## 10. Deterministic Ordering Does Not Mean a Consistent Snapshot

A unique tie-breaker eliminates ambiguous ordering among tied rows. Yet between two calls, data can change:

1. The caller fetches page one ordered by `createdAt DESC, id DESC`.
2. A new order is inserted ahead of older orders under that ordering.
3. The caller fetches the next page using an offset.

The new order can shift older orders into the next page. The caller may observe duplicates or skipped items compared to an ideal scan over the initial snapshot, even though every query uses deterministic ordering.

Therefore distinguish:

- **Tie-breaker:** resolves ordering among entities tied on the primary sort key.
- **Snapshot/transaction consistency:** determines which data version is observed across multiple queries.
- **Traversal method:** offset vs. a seek/keyset mechanism supported by the module.

If you need to iterate over large or changing datasets, you may need scrolling/keyset mechanisms and key tuples suited to module capabilities. Adding `Top100` does not create a cursor or a snapshot across multiple reads.

The examples assume `createdAt` and `total` are non-null. If nulls are allowed, check the data store's null-ordering semantics. Null-handling hints on sorts are not a promise that every module executes them identically.

## 11. Limiting in the Repository Differs from Slicing a List in Java

Example that slices only after receiving the list:

```java
List<PurchaseOrder> all = repository
        .findByTenantIdAndStatusOrderByCreatedAtDescIdDesc(tenantId, status);

List<PurchaseOrder> firstThree = all.stream().limit(3).toList();
```

The snippet above may have loaded every matching entity before keeping three elements in Java. A `Top3` derived query expresses the limit intent at the query layer, allowing the module to apply an appropriate mechanism.

However, a small limit does not guarantee low cost in every case:

- The database may still have to scan or sort lots of data to find the top three rows.
- Unsuitable indexes can make predicates and sorting expensive.
- Joins and relationship fetching can make intermediate row counts larger than the returned entity count.
- Certain fetch-join combinations with pagination/limits in JPA have specific restrictions or can lead to in-memory processing depending on provider and configuration.

For the example filtering by tenant and status then sorting by timestamp, consider indexes matching the query shape. Concrete choices must rest on the database engine, data distribution, and real execution plans, not merely on having `Top` in the method name.

Nor should you infer from `findTop100By...` that `deleteTop100By...` deletes batches of exactly 100 entities. Limit support for read queries does not automatically carry over to delete operations in every module.

## 12. Method Names Only Apply According to the Active Query Source

The interpretations in this lesson apply to queries derived from the method name. If a method has a fragment implementation or resolves to a declared query, follow the contract of that mechanism.

In particular, adding `First` to a method annotated with `@Query` is not a universal way to rewrite declared JPQL/SQL into a limited query. Likewise, `OrderBy` in a method name must not be assumed to rewrite every named query.

With declared queries, use the sorting, pagination, or limiting mechanisms supported by the module for that query type. Before diagnosing "Top is not working," check whether the method is actually going through name derivation.

Auditing metadata must also be understood separately. A timestamp populated by auditing infrastructure can serve as a sort key if mapping allows, yet auditing does not choose a default order or guarantee that value expresses the exact "newest" concept required by the business.

## 13. Common Mistakes and Fixes

| Symptom | Possible Cause | How to Address |
| --- | --- | --- |
| Gets one order, but not the newest | Has `First` without appropriate sorting | Add `OrderByCreatedAtDesc` and a suitable tie-breaker |
| Result order shifts when timestamps match | Missing a unique tie-breaker key | Add `id` or an appropriate unique key tuple |
| Method returns huge numbers of entities | Has `OrderBy` without limit/pagination | Choose `TopN`, `Limit`, or `Pageable` as needed |
| Property error in name or Sort | Used SQL column name or old Java name | Cross-check domain metadata and property path |
| `Top5` returns two elements | Only two entities match the condition | Treat as normal if data matches expectations |
| `Optional` fails with multi-result Top | Cardinality contract mismatch | Pick a multi-element type supported by the module |
| Passing sort leaves primary priority unchanged | Static `OrderBy` is still combined ahead | Use a single clear sort source or verify merge order |
| Cannot tell if more data exists after TopN | List lacks continuation metadata | Choose `Slice`/`Page` or module-appropriate API |
| Per-group top mistaken for global top | Whole-query limit is not per-group ranking | Design dedicated grouping/ranking query when needed |
| Name has First yet declared query is unlimited | Assumed name keyword modifies declared query | Check query source and corresponding limit mechanism |

## 14. Practice Exercises

### Exercise 1: Read the Method Name Accurately

Translate this signature into business requirements:

```java
List<PurchaseOrder> findTop5ByTenantIdAndStatusOrderByTotalDescCreatedAtAscIdAsc(
        String tenantId,
        OrderStatus status);
```

**Hint:** select orders with the matching tenant and status, prioritize larger totals, break total ties by earlier creation timestamp, break remaining ties by ascending id, and finally return at most five orders.

### Exercise 2: Fix the "Newest Order" Contract

An existing method is:

```java
Optional<PurchaseOrder> findFirstByTenantIdAndStatus(
        String tenantId, OrderStatus status);
```

The caller treats it as "newest order." Fix the name so intent is explicit on the given model.

**Hint:** use `findFirstByTenantIdAndStatusOrderByCreatedAtDescIdDesc(...)`. Then confirm `createdAt` is genuinely the timestamp the business wants to compare.

### Exercise 3: Choose List, Slice, or Page

Pick the starting contract for three screens:

1. A widget displaying up to five newest orders.
2. A list with a "load more" button, not showing a total count.
3. A table showing page numbers and total result count.

**Hint:** respectively consider a `Top5`-bounded list, `Slice` with `Pageable`, and `Page` with `Pageable`, after verifying module support for the respective return types.

### Exercise 4: Test Cases That Expose Ordering Bugs

When integrating a `Top3` method into an application, test data should include:

- More than three matching orders so the limit actually takes effect.
- Two orders with identical `createdAt` to verify the `id` tie-breaker.
- A newer order belonging to the wrong tenant or wrong status to verify filter scope.
- Fewer than three orders and zero orders to confirm valid result sizes.

If pagination is also tested, step through subsequent pages and check total/continuation metadata per the chosen contract. Checking only that the first list has three items is not enough to prove ordering, filter scope, and page semantics are all correct.

## 15. Key Takeaways

- `OrderBy` expresses static ordering, while `First` and `Top` express limits; without sorting, "first" has no defined business meaning.
- `First` and `Top` are interchangeable in supporting derivation mechanisms; omitting a number defaults the limit to one.
- A limit of N means at most N results, not a promise of always getting N and not fetching the Nth element alone.
- A unique tie-breaker makes ordering deterministic on static data, yet does not create a consistent snapshot across multiple queries.
- `Sort`, `Limit`, `Pageable`, `Slice`, and `Page` address different needs; choose combinations and return types supported by the module.
- Result limits, projection mappings, performance, and per-store capabilities must be evaluated together; a method name does not replace understanding the actual query source.
