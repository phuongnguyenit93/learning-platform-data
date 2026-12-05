# Page, Slice, and Window Based on Store Capabilities

One screen needs the total number of pages, a list only needs a "load more" button, and a data-processing job needs a position to resume traversal. All three fetch data in chunks, yet they require different result contracts. Using the same return type for every case can cause the application to count data unnecessarily or lack the information needed to continue querying properly.

In the **Query Result Types** chapter of **SPRING_DATA_COMMONS**, this lesson explains `Page`, `Slice`, and `Window`, relating them to `Pageable`, `ScrollPosition`, sorting, and projections. The focus is on distinguishing the abstractions Commons provides from the combinations that the actual storage module supports.

## 1. Three Result Types Answering Three Needs

| Type | What does the caller receive? | Information not included by default |
| --- | --- | --- |
| `Page<T>` | Page content, page information, and total result/page metadata | Does not create a consistent snapshot across multiple reads |
| `Slice<T>` | Slice content, page information, and whether a next slice exists | Does not have `totalElements` or `totalPages` like `Page` |
| `Window<T>` | Window content, whether more results exist, and positions to continue scrolling | Does not have total counts or total pages like the `Page` contract |

`Page` extends `Slice`, so it has the basic behaviors of a slice plus total-count metadata. `Window` is a separate scrolling abstraction, not another name for `Page`.

All three types contain bounded data from the current fetch. They are not equivalent to an open `Stream` or a reactive publisher that can emit data later.

The initial decision point is the caller's need:

```text
Need total count and total pages?
    -> Consider Page

Don't need totals, just need to continue page by page?
    -> Consider Slice

Need to continue from a scrolling position?
    -> Consider Window if supported by the module
```

After this choice, you must still confirm whether the query shape, version set, module, and data store can fulfill that contract.

## 2. Distinguishing Query Inputs from Result Outputs

These types often appear together but serve different roles:

| Role | Representative abstraction | Contents |
| --- | --- | --- |
| Paged access request | `Pageable` | Page index, size, and sort |
| Scrolling continuation position | `ScrollPosition` | An offset or keyset position according to the supported mechanism |
| Ordering | `Sort` | Properties and sort directions |
| Result with total count | `Page<T>` | Page content and total metadata |
| Result without requiring totals | `Slice<T>` | Slice content and next-slice availability |
| Result with continuation position | `Window<T>` | Window content and scrolling positions |

`Pageable` is not a result set. `Window` does not define the requested size solely by its return type name: the size must come from a limiting mechanism supported by the module, such as the `First`/`Top` keyword in a derived query.

A method returning `List<T>` and taking `Pageable` also does not automatically return total counts or `hasNext`. The output type is part of the contract; you cannot infer full metadata solely because the method has a pagination parameter.

## 3. Model Used in Examples

Suppose the `PurchaseOrder` domain has the following Java properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `tenantId` | `String` | Organization scope owning the data |
| `status` | `OrderStatus` | Business status |
| `createdAt` | `Instant` | Creation timestamp, assumed non-null |
| `total` | `BigDecimal` | Total amount |

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

The main synchronous examples below use **Spring Data JPA** with a fully mapped entity. Constructors, accessors, persistence configuration, and transactions are omitted to focus on result contracts. The scrolling examples assume the JPA module version in use supports derived queries returning `Window` and the corresponding `ScrollPosition` type.

The ordering throughout is:

```text
createdAt ASC, id ASC
```

`id` disambiguates orders with the same creation timestamp. Property names in `Sort` or derived query names are Java names recognized by the mapping, not physical SQL column names.

Tenant scope and status must remain unchanged when moving from one chunk of results to the next. A position obtained from a previous query does not carry over or automatically reapply the business conditions of that call.

## 4. Page: A Page Together with Total Result Count

### 4.1. Signature and Invocation

Spring Data JPA repository example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByTenantIdAndStatus(
            String tenantId,
            OrderStatus status,
            Pageable pageable);
}
```

The caller passes a page request:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort order = Sort.by(Sort.Direction.ASC, "createdAt")
        .and(Sort.by(Sort.Direction.ASC, "id"));

Page<PurchaseOrder> page = repository.findByTenantIdAndStatus(
        "tenant-a",
        OrderStatus.PAID,
        PageRequest.of(0, 3, order));
```

Page indices start at `0`. With a size of `3`, page `0` requests the first three results, and page `1` requests the next chunk according to the module's access mechanism.

Commonly used metadata:

```java
page.getContent();          // Content of the current page
page.getNumber();           // Current page index
page.getSize();             // Requested page size
page.getNumberOfElements(); // Actual number of elements in this page
page.getTotalElements();    // Total number of results matching the criteria
page.getTotalPages();       // Total number of pages per metadata
page.hasNext();            // Whether a next page exists
```

`getSize()` differs from `getNumberOfElements()`: requesting three elements does not mean the last page always has all three elements.

### 4.2. Total Count Has Its Own Cost

To provide totals, the module may execute one query to fetch the content and one count query. The framework can also derive the total from the content and page position in certain cases, so you should not claim that every call returning `Page` always runs exactly two queries.

What matters is understanding that `Page` has an obligation to supply total metadata, and fulfilling that obligation can be more expensive than just fetching a slice of data.

For complex queries, counting must preserve:

- The same tenant scope and business filters.
- The same unit to count, such as the root entity rather than intermediate joined rows.
- Relevant `distinct`, grouping, or projection semantics.

In Spring Data JPA, a declared query may need an appropriate `countQuery` if it cannot be derived accurately. Returning the right page content does not prove the total count is also right.

### 4.3. Page Fits When the Caller Truly Needs Totals

A table showing "page 2 of 8" or "23 orders total" has a valid reason to use `Page`. If the screen only shows subsequent items, computing the total may not deliver value commensurate with its cost.

Furthermore, the total and the content may be fetched via separate operations. The level of consistency between them depends on transactions, isolation levels, and the data store. `Page` does not turn those queries into a single immutable shared snapshot.

## 5. Slice: Knowing More Data Exists Without Requiring Totals

### 5.1. Signature

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Slice<PurchaseOrder> findSliceByTenantIdAndStatus(
        String tenantId,
        OrderStatus status,
        Pageable pageable);
```

`Slice` in the example method name is descriptive text in the subject before `By`; the return type is what defines the result contract. The method still filters by tenant and status.

Callers can use the same `PageRequest` and `Sort` as in the `Page` example:

```java
Slice<PurchaseOrder> slice = repository.findSliceByTenantIdAndStatus(
        "tenant-a",
        OrderStatus.PAID,
        PageRequest.of(0, 3, order));

boolean more = slice.hasNext();
```

`Slice` does not provide `getTotalElements()` or `getTotalPages()` like `Page`. You cannot deduce the exact total solely from the current slice size and a flag indicating more data exists.

### 5.2. How It Knows More Results Exist

A common implementation technique is requesting one extra element beyond the slice size. If `3` are requested, the module may read up to `4` to determine whether a next slice exists, then return the three content elements.

This is a common implementation pattern, not a guarantee that every store uses the exact same SQL statement or exact same number of round-trips. The point of the contract is that the caller receives content and continuation capability without requiring an exact total count.

Do not write your own:

```java
boolean hasNext = list.size() == requestedSize;
```

If the total number of results happens to equal the requested size, the list is full-sized yet there are no further elements. `Slice` needs additional information to distinguish that case.

### 5.3. Moving to the Next Slice

In a synchronous loop with a supporting module, slice metadata can be used:

```java
Pageable request = PageRequest.of(0, 3, order);

while (true) {
    Slice<PurchaseOrder> slice = repository.findSliceByTenantIdAndStatus(
            tenantId, OrderStatus.PAID, request);

    for (PurchaseOrder purchaseOrder : slice) {
        process(purchaseOrder);
    }

    if (!slice.hasNext()) {
        break;
    }

    request = slice.nextPageable();
}
```

`process(...)` is an illustrative business processing step. The loop does not automatically create a snapshot or an error recovery mechanism.

More importantly, changing `Page` to `Slice` can avoid the need to count totals, but it does not turn offset pagination into keyset pagination. With an offset-based implementation, deep slices can still pay the cost of skipping large amounts of data.

## 6. Window: A Result Window Together with Scrolling Positions

### 6.1. Content and Position Are Two Distinct Parts

`Window<T>` describes a chunk of data during scrolling. Key operations include:

```java
window.getContent();
window.size();
window.isEmpty();
window.hasNext();
window.positionAt(index);
```

`positionAt(index)` returns the position of the element at that index according to the scrolling mechanism. The position can be used to request the chunk after the marked element; it is not a total count, page number, or next entity.

`window.size()` is the actual number of elements in the window. It does not replace configuring the requested size for the next query.

### 6.2. Illustrative Scrolling Signature in Spring Data JPA

With a supporting version set and query shape:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

Window<PurchaseOrder> findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
        String tenantId,
        OrderStatus status,
        ScrollPosition position);
```

`First3` sets the limit size of the window via the derived query mechanism. `ScrollPosition` is a special parameter to specify where to resume, not an argument for filter conditions.

The `ScrollPosition` type is a general abstraction; a module may support only certain position types or have limitations depending on the query type. Do not change a signature to `Window` on an arbitrary repository and assume it will work.

### 6.3. Loop Resuming from the Last Position

Example of keyset iteration on a module confirmed to support it:

```java
ScrollPosition position = ScrollPosition.keyset();

while (true) {
    Window<PurchaseOrder> window = repository
            .findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                    tenantId,
                    OrderStatus.PAID,
                    position);

    if (window.isEmpty()) {
        break;
    }

    for (PurchaseOrder purchaseOrder : window) {
        process(purchaseOrder);
    }

    if (!window.hasNext()) {
        break;
    }

    position = window.positionAt(window.size() - 1);
}
```

Check for emptiness before taking `size() - 1`. A final window may contain fewer than three elements; having fewer elements than the limit is not an error.

The last position of the window is being used as a processed checkpoint. The subsequent query continues by excluding that checkpoint, rather than requesting to reprocess the last element itself.

Do not recreate the initial position inside every loop iteration: doing so can cause the application to repeatedly read the beginning forever.

## 7. Window Does Not Mean Keyset in Every Case

### 7.1. Offset Scrolling

Offset scrolling continues using an offset-based position. It can still suffer deep-access costs or position drift when data changes, similar to the issues of offset pagination.

If supported by the module, the initial position is expressed as:

```java
ScrollPosition initial = ScrollPosition.offset();
```

Distinguish the initial position from a specific position:

| Value | Interpretation |
| --- | --- |
| `PageRequest.of(0, 3)` | Request the first page, page index equal to `0` |
| `ScrollPosition.offset()` | Initial scrolling position, no elements traversed yet |
| `ScrollPosition.offset(0)` | A specific offset position marking the element at offset `0`; continues after that mark |
| `window.positionAt(window.size() - 1)` | Position of the last element in the current window |

Because the continuation mechanism excludes the given marker, do not replace the initial position with `offset(0)` by reasoning "the first page also starts at 0". The two abstractions use different conventions.

### 7.2. Keyset Scrolling

Keyset scrolling continues based on the sort-key values of the last read marker, instead of merely asking to skip N results.

With sort:

```text
createdAt ASC, id ASC
```

and the last marker `(lastCreatedAt, lastId)`, the continuation condition can be envisioned as:

```sql
createdAt > :lastCreatedAt
or (createdAt = :lastCreatedAt and id > :lastId)
```

The tenant and status conditions must still remain outside that continuation group. This is a logical model to understand keyset scrolling, not a statement to copy verbatim into every store. The supporting module is responsible for translating the position into the corresponding query.

If you switch to descending order, the comparison operators and continuation logic must match accordingly. Do not reuse an old position with a different sort and expect iteration to remain correct.

### 7.3. Prerequisites for Clear and Effective Keyset Scrolling

- The sort key set must produce a total order; a unique identifier is usually a useful final key.
- Key values must be available for position extraction. With JPA keyset scrolling, the sorted properties must satisfy that mechanism's non-null requirements.
- If using a projection directly, the result must provide the properties needed for keyset extraction as required by the module.
- Filters and sort must remain consistent while continuing the same traversal.
- The query and indexes must align to leverage the seek predicate; keyset does not guarantee every query is fast on its own.

A cursor containing only `id` is insufficient to represent a `(createdAt, id)` sort if the mechanism requires both values and has no valid way to recover them.

## 8. Comparison on the Same Dataset

Suppose a query selects one specific tenant and status `PAID`, with ids ordered by `createdAt ASC, id ASC`:

```text
101, 102, 103, 104, 105, 106, 107
```

Each fetch size is `3`, and data does not change throughout the example.

| Contract | First fetch | Representative metadata | How to advance |
| --- | --- | --- | --- |
| `Page` | `101, 102, 103` | Total `7`, total pages `3`, has next page | Request page `1` |
| `Slice` | `101, 102, 103` | Has next slice, does not require total `7` | Use `nextPageable()` when `hasNext()` |
| `Window` | `101, 102, 103` | Has next window and position at `103` | Pass the last position into the scrolling query |

The second fetch has `104, 105, 106`; the final one has `107` and no further chunk.

Identical content does not make the three contracts equivalent. `Page` adds total counts, `Slice` manages continuation via pageable, and `Window` uses a scrolling position that may be offset or keyset.

If the total were only three elements, the first fetch would still contain three elements, yet there would be no next chunk. This case should be included in test data to avoid computing `hasNext` via simple size comparison.

## 9. Evaluating Capabilities by Store, Module, and Query Shape

Asking "Does Spring Data have a Window type?" is not enough to determine whether a method is valid. Multiple layers must be examined:

```text
Commons provides the abstraction
        |
        v
The module supports this result type and parameter
        |
        v
The specific query kind supports that mechanism
        |
        v
Provider / driver / store meets execution requirements
        |
        v
Mapping and data satisfy the contract
```

| Context | What to confirm |
| --- | --- |
| JPA repository with derived query | Ability to return `Page`/`Slice`, scrolling per version set, position type, mapping, and sort |
| JPA with declared JPQL/SQL, named query, or procedure | Do not infer support for all query sources from derived scrolling support; verify paging, count, sort, and scrolling separately |
| Document repositories like MongoDB | Result types/methods supported by the module, sort semantics, count, and scrolling for the query shape in use |
| JDBC and R2DBC | Distinguish synchronous from reactive modules; sharing a relational database does not make result contracts identical |
| Search engines or services with custom continuation tokens | The backend's token may belong to its own API and does not automatically equate to `ScrollPosition` or `Window` |
| Custom repository fragment | The implementation must actually produce accurate metadata, not merely return an object named after the desired type |

A backend API having a cursor does not prove the Spring Data module maps it to `Window`. Conversely, returning `Window` does not prove the implementation uses a server-side cursor or keyset; it might be using offset.

### 9.1. Do Not Infer Reactive Support from a Wrapper

Commons having `Page`, `Slice`, and `Window` does not mean every reactive repository accepts:

```text
Mono<Page<T>>
Mono<Slice<T>>
Mono<Window<T>>
```

Verify whether the module supports the specific signature. A module may support a publisher of entities together with a limit/paging request without automatically providing totals through the same wrapper type.

If an application design needs both data and totals in a reactive flow, it may need to coordinate separate queries according to module capabilities. Even then, cost and consistency level must be assessed, rather than simply wrapping results in a DTO with a `total` field.

### 9.2. Avoid Absolute Claims by Store Name

Even within a single module, support can differ across derived queries, string queries, native queries, projections, or procedures. Therefore, a project's decision table should record the exact version set and confirmed query type, instead of merely writing "JPA supports it" or "MongoDB does not support it" for every case.

## 10. Projections, Result Transformation, and Continuation Information

`Page`, `Slice`, and `Window` can hold entities or a projection type supported by the module. For example, if the caller only needs id and total amount, there is no need to expose the full entity.

However, a direct projection for keyset scrolling must retain the keys that the scrolling mechanism uses to build positions. If sorting by `createdAt` and `id` while the result only includes `total`, the module may fail to extract a valid keyset.

Distinguish two situations:

1. **Querying directly into a projection missing keys:** can lose the information needed for scrolling right at the query layer.
2. **Receiving a valid Window first and then mapping its content to a DTO:** the container's `map` operation is designed to transform content while preserving the associated metadata/position contract.

Similarly, using `page.map(...)` or `slice.map(...)` preserves metadata when transforming content. If you just call `getContent()`, map to a `List`, and manually construct a new container, the application becomes responsible for not corrupting totals, continuation info, or positions.

Auditing is also a separate concern: a `createdAt` field populated by auditing infrastructure can serve as a sort key, but auditing does not guarantee uniqueness, snapshots, or that a cursor stays valid as data changes.

## 11. Data Consistency and Cost When Traversing Multiple Chunks

### 11.1. Offset Can Drift

The caller reads the first chunk and then a new row is inserted ahead of the current order. The next offset fetch may shift and return an already-seen row or skip a row relative to a pass over the initial snapshot.

Adding a unique secondary key resolves sort ties; it does not prevent drift caused by inserts/deletes between two queries.

### 11.2. Keyset Is Not an Automatic Snapshot Either

Keyset continues by sort-key values, avoiding direct dependence on the number of skipped rows. However, if an entity changes its sort-key value or filter status during traversal, it can cross the continuation boundary.

Distinguish the goals:

- A feed displaying live changing data may tolerate a certain amount of drift.
- An export requiring a consistent result set may demand a snapshot, cutoff marker, or transaction mechanism suited to the store.
- A processing job may need to save checkpoints and be idempotent when retried after failure.

`Window` only provides the result-chunk and position contract; it does not automatically implement all of those mechanisms.

### 11.3. Do Not Hold All Entities in Memory Just Because You Windowed

Reading window by window limits the content returned per call. Yet if the application accumulates everything into one list, or keeps a JPA persistence context open too long with many managed entities, memory can still grow substantially.

Organizing chunked transactions, resource management, and checkpoints must be designed around the workload. Do not alter transaction boundaries solely to reduce memory while ignoring business consistency requirements.

### 11.4. Count, Offset, and Seek Have Different Cost Profiles

| Mechanism | Costs to observe |
| --- | --- |
| Total count of `Page` | Counting may scan substantial data or process joins/grouping |
| Deep offset access | Store may have to scan/skip many results before the target position |
| Keyset | Requires seek predicates, total ordering, and suitable indexes |
| Any entity content | Mapping, relationship loading, and intermediate row counts can still be significant |

Do not pick `Window` merely based on a slogan like "always fastest". The contract serving the caller and how the store executes it determine the right choice.

## 12. Designing an Application Contract Above the Repository

When returning results through an API, expose the information actually available:

| Application contract | Appropriate information |
| --- | --- |
| Numbered-page table | Content, page index, size, total elements, and total pages if `Page` is chosen |
| Load-more list | Content and `hasNext`, without fabricating totals |
| Cursor-based stream | Content, `hasNext`, and an application-defined continuation token |

Do not take the element count of a `Slice` and call it `totalElements`. Do not take an offset in a `Window` and assume it is a page number.

`ScrollPosition` is an internal scrolling abstraction; it does not define a public cursor format guaranteed stable across application versions. If a cursor is needed in an API, design its representation and validate it alongside the query scope, filters, and sort.

Do not reuse a token from one traversal for a different tenant, status, or ordering. When those conditions change, the caller should start a new traversal per the application contract.

## 13. Common Errors and Verification Guidelines

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Using Slice yet trying to read total count | Wrong metadata contract chosen | Switch to `Page` if totals are genuinely needed |
| Returning Page with wrong total | Count query or count unit mismatches content | Compare filters, joins, distinct, and projection |
| Incorrectly reporting more data when count is N | Inferring `hasNext` from size | Use the module's continuation detection mechanism |
| Switched to Slice yet deep pages stay slow | Still using offset | Evaluate access pattern and store's keyset support |
| Window keeps repeating the beginning | Always passing the initial position | Continue from the last processed position |
| Error when obtaining last position | Window is empty yet `positionAt(-1)` is called | Check for emptiness before taking the position |
| Skipping first element in offset scrolling | Confusing initial position with specific offset `0` | Use `ScrollPosition.offset()` for proper initialization |
| Cannot create keyset for projection | Missing sort key or invalid key data | Check projection, non-null requirements, and mapping |
| Window signature rejected | Module, version, or query source does not support it | Verify the exact combination rather than merely importing the class |
| Duplicates/skips when data changes | Confusing deterministic ordering with a snapshot | Evaluate concurrency, sort keys, and consistency model |

## 14. Practice Exercises

### Exercise 1: Choosing the Result Type

Choose a starting point for these requirements:

1. An admin page must display total orders and total pages.
2. A mobile list only has a load-more button and does not need totals.
3. A batch job traverses many orders by continuation marker, and the module is confirmed to support keyset scrolling.

**Hint:** `Page`, `Slice`, and `Window`, respectively. Next, confirm the matching query shape and version set; the abstraction name alone is not enough to guarantee a valid signature.

### Exercise 2: Distinguishing Size from Continuation

A slice requests three elements. Consider two datasets with totals of three and four matching entities, respectively.

**Analysis:** Both initial fetches can return three elements, yet `hasNext` must differ. This is why `content.size() == 3` is insufficient to compute continuation.

If using `Page`, expected total metadata is three and four on a stable dataset. If using `Slice`, providing those two total numbers is not required.

### Exercise 3: Identifying Keys Needed for Keyset

The query sorts by `createdAt ASC, id ASC`, yet the projection only exposes `total`.

**Analysis:** The projection does not supply the values needed to extract a position for the key set. You need to adjust the projection or the query approach according to the module's requirements. Changing `Slice` to `Window` alone does not supply complete keyset data.

### Exercise 4: Designing Meaningful Test Cases

When integrating the repository into the application, prepare these cases:

- No matching entities: empty container and no attempt to read a position at a negative index.
- Exact requested size: do not report a next chunk if data is genuinely exhausted.
- More than one chunk: fetch the exact unprocessed entities on unchanged data.
- Multiple entities with identical `createdAt`: order remains deterministic via `id`.
- Entities with wrong tenant or status: excluded from both content and counts.
- Direct projection: includes sufficient keys if using keyset.
- Complex declared query: `Page` total is checked with the same filters as content.

If the job requires consistency while data changes, add concurrency scenarios matching that requirement. Do not treat results from a static dataset as proof that every traversal creates a snapshot.

## 15. Key Takeaways

- `Page` provides total counts, `Slice` provides page-based continuation info, and `Window` provides scrolling positions; they do not substitute for one another merely by changing the return type.
- Avoiding total counts does not automatically eliminate offset; using `Window` also does not automatically guarantee keyset.
- Initial scrolling position, specific offset, and page index are distinct concepts.
- Keyset requires a total order, suitable key values, and the ability to extract keys from results per module requirements.
- Commons provides the abstractions; the module, version, query type, and mapping determine whether an actual signature is supported.
- Each choice must be evaluated together with projections, query cost, transactions, data consistency, and the application contract.
