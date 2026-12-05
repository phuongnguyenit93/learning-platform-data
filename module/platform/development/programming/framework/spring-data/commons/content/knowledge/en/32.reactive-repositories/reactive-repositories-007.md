# Page, count, Sort, and Pageable Limits by Implementation

## 1. Reactive Does Not Automatically Turn Every Query into a Page

In the **Reactive Repositories** chapter of the **SPRING_DATA_COMMONS** module, two layers must be distinguished:

- Shared abstractions such as `Page`, `Slice`, `Pageable`, and `Sort`.
- The query, pagination, and counting capabilities of a specific storage module.

A data type existing in Spring Data Commons does not mean every reactive repository supports using that type in every method signature.

For example, these three results mean different things:

~~~java
Flux<Product> content;
Mono<Long> total;
Mono<Page<Product>> response;
~~~

`content` is a stream of products. `total` is a count result. `response` is a page object that a service may assemble itself from content and metadata.

Do not assume that merely declaring a derived query returning `Mono<Page<Product>>` causes the framework to execute both a content query and a count query for every reactive store.

The goal of this lesson is to clarify what belongs to the common contract, what must be orchestrated by the application, and what depends on the data store implementation.

## 2. What Does Each Abstraction Describe?

| Abstraction | Description | Does Not Guarantee by Itself |
| --- | --- | --- |
| `Sort` | Properties and sort directions | Store supports every requested property, null ordering, or collation |
| `Pageable` | Requests page position, size, and sort; can represent an unpaged request | Repository can execute every form of paging automatically |
| `Page<T>` | Page content together with total element count and page count metadata | Total is queried accurately, cheaply, or from the same snapshot as content |
| `Slice<T>` | A slice of content along with whether a next slice exists | Has total element count or allows jumping to the last page |
| `Flux<T>` | Stream of zero to many elements | Includes total element count or pagination metadata |
| `Mono<Long>` from count | One count result when the publisher executes | Count shares the exact filter or observation point as the content query |

`Pageable` describes a request. `Page` and `Slice` describe a result. Do not treat a `Pageable` argument as a promise that the result will be a `Page`.

### 2.1. PageImpl Is a Result Object

The application can construct:

~~~java
Page<Product> page =
        new PageImpl<>(content, pageable, total);
~~~

Here, `content`, `pageable`, and `total` must be supplied by application code. The constructor does not send queries to the database itself.

Wrapping data in `PageImpl` also does not turn two queries run at different times into a consistent snapshot.

### 2.2. A Reactive Page Still Needs to Collect One Page's Content

If an API returns `Mono<Page<T>>`, it typically must wait for the page content and required metadata before emitting the result object.

This differs from a `Flux<T>`, which can emit element by element. Choosing `Page` is a response-shape choice, not the only way for a reactive API to return a list.

## 3. Reactive Interfaces Do Not Copy the Synchronous API Verbatim

Representative signatures to recognize:

| Contract | Representative Method | Result |
| --- | --- | --- |
| `ReactiveCrudRepository<T, ID>` | `findAll()` | `Flux<T>` |
| `ReactiveCrudRepository<T, ID>` | `count()` | `Mono<Long>` |
| `ReactiveSortingRepository<T, ID>` | `findAll(Sort sort)` | `Flux<T>` |
| Supporting module query method | Method accepting `Pageable` | Typically streams content per module capabilities |

Do not assume `ReactiveCrudRepository` already has a `findAll(Pageable)` method returning results like a synchronous paging repository.

Also do not assume that merely extending the sorting repository guarantees having all CRUD methods. Choose the right module interface or combine the required interfaces per the API of the version in use.

For instance, a store-specific interface for R2DBC or reactive MongoDB may aggregate several capabilities. That aggregation belongs to the module interface; it does not give every other repository the same API.

### 3.1. Reactive Wrapper Types Do Not Automatically Add Query Capabilities

Declarations like the following are not universal formulas across all modules:

~~~java
Mono<Page<Product>> findByCategory(String category, Pageable page);
Flux<Page<Product>> findByCategory(String category, Pageable page);
~~~

Check the query methods and return types supported by the module. A reactive repository might support accepting `Pageable` to bound content without supporting automatic generation of a `Page` result with a total.

Conversely, an **application-written service** can certainly return `Mono<Page<Product>>` by orchestrating queries itself. These two facts do not conflict.

## 4. Pageable May Apply Only Limit and Offset

A module-supported derived query might look like:

~~~java
Flux<Product> findByCategoryAndActiveTrue(
        String category,
        Pageable pageable);
~~~

According to that query's contract, the framework can translate the page request into a store row limit, starting position, and sort.

This does not by itself provide:

- Total number of products matching the condition.
- Total number of pages.
- An additional count query.
- A shared snapshot between content and another query.

For example, receiving 20 elements with a page size of 20 does not tell you whether the full dataset has 20, 21, or millions of elements.

### 4.1. Page Position and Offset

With offset-based pagination:

~~~text
offset = pageNumber × pageSize
~~~

`PageRequest` uses 0-based page numbering. Page 2 with size 20 has offset 40.

The application should define a clear API convention if the UI displays 1-based page numbers. Do not subtract or add 1 inconsistently across multiple layers.

### 4.2. Unpaged Is Not a Very Large Page Size

`Pageable` can represent an unpaged request. Not every method handling a pageable should call `getOffset()` or `getPageSize()` while ignoring that state.

If an endpoint requires pagination, validate the request and only construct bounded `PageRequest` instances. If unpaged requests are permitted, define a dedicated handling branch and resource contract.

## 5. Count Is a Query with Its Own Scope and Cost

`repository.count()` typically counts all entities in the repository's scope, without automatically carrying over filters used in another content query.

A semantically flawed example:

~~~java
Flux<Product> content =
        repository.findByCategoryAndActiveTrue("BOOK", pageable);

Mono<Long> total = repository.count();
~~~

If the repository also contains products from other categories or inactive products, `total` does not match the paginated content.

An appropriate count needs the same business predicates:

~~~java
Mono<Long> countByCategoryAndActiveTrue(String category);
~~~

Beyond category and active status, you must also consider tenant, access permissions, soft deletes, and every other endpoint filter.

### 5.1. Which Result Set Is Being Counted?

For simple queries, total may be the number of entities satisfying the predicate. With joins, distinct, grouping, or complex projections, determine the unit being counted.

For example, a product with three related rows can appear three times in a raw join result. `COUNT(*)` over the join is not automatically the count of distinct products.

The count of a grouped query may also need to count groups rather than source rows. Do not copy a naive count into every custom query.

### 5.2. Flux.count Differs from Repository Count

Consider:

~~~java
repository.findByCategoryAndActiveTrue(category, pageable)
        .count();
~~~

Reactor's `count()` counts the elements emitted by that stream. If the query was already page-limited, it typically counts only the page's content, not the total dataset prior to pagination.

Conversely, calling `findAll().count()` can require reading the entire data stream to count it. It is not automatically optimized into a store-side count query merely because the pipeline ends with an operator named `count`.

When a database-level count is needed, use a count API or query supported by the module.

### 5.3. Reactive Does Not Make Count Free

Reactive helps describe and coordinate I/O under a suitable non-blocking model. It does not eliminate the work the database must do to determine the count.

An exact count over a large set may require scanning many entries, evaluating predicates, or running a separate execution plan. Indexes can help, but do not assume every count is a fixed-cost metadata lookup.

If using estimates, cached counts, or statistical metadata, clearly document that the total is an estimate or may lag. Do not present it as an exact total of the same query without an explicit contract.

## 6. Sort Must Be Translated and Supported by the Store

`Sort` describes properties and directions, for example:

~~~java
Sort sort = Sort.by(Sort.Direction.DESC, "createdAt")
        .and(Sort.by(Sort.Direction.DESC, "id"));
~~~

Execution also depends on:

- Mapping between model property names and stored fields or columns.
- The store's ability to sort by that field.
- Indexes and query plans.
- Null handling rules, collation, and data types.
- Query shape, such as joins or aliased projections.

Do not assume a DTO field name is automatically a valid persistence property.

### 6.1. A Tie-Breaker Key Is Needed When Paginating

If sorting only by `createdAt`, multiple products may share the same timestamp. The store is not obligated to return tied rows in a consistent order unspecified by the application.

Adding a suitable tie-breaker key, such as `id`, establishes deterministic order among rows with the same timestamp in the observed dataset.

This does not prevent page drift when data is inserted or deleted between requests. Deterministic ordering and a stable snapshot are two different requirements.

### 6.2. Controlling Client-Supplied Sort

An API should map allowed sort keys to known properties. Do not pass an arbitrary client string into every query.

Beyond validity, control cost as well. A properly mapped property without an efficient access path can still trigger a large sort.

Options such as case-insensitivity or null ordering must also be verified against the module and store; a hint in the abstraction does not automatically become a feature executed identically by every backend.

## 7. R2DBC Example: Service Composing Page from Content and Count

The following example uses Spring Data R2DBC, Reactor, and Java with `record` support. Each public type is placed in its own file. The application supplies the connection factory, mapping, and appropriate repository scanning.

The key point is that the repository returns `Flux` and `Mono<Long>`, while the service constructs `Page`. The example does not claim every reactive store supports these exact signatures verbatim.

### 7.1. Entity and Return Data

~~~java
import java.math.BigDecimal;
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("product")
public record Product(
        @Id Long id,
        String category,
        boolean active,
        BigDecimal price,
        Instant createdAt) {
}
~~~

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record ProductView(
        Long id,
        String category,
        BigDecimal price,
        Instant createdAt) {

    public static ProductView from(Product product) {
        return new ProductView(
                product.id(),
                product.category(),
                product.price(),
                product.createdAt());
    }
}
~~~

### 7.2. Repository with Separate Content and Count Queries

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.r2dbc.repository.R2dbcRepository;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ProductRepository
        extends R2dbcRepository<Product, Long> {

    Flux<Product> findByCategoryAndActiveTrue(
            String category,
            Pageable pageable);

    Mono<Long> countByCategoryAndActiveTrue(String category);
}
~~~

Both methods use the same category and active conditions. Sort and page limits apply only to the content query; the total query does not count only the page-sliced subset.

### 7.3. Service Validating Input and Assembling the Result

~~~java
import java.util.Objects;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Mono;

@Service
public class ProductPageService {

    private final ProductRepository products;

    public ProductPageService(ProductRepository products) {
        this.products = products;
    }

    public Mono<Page<ProductView>> findPage(
            String category,
            int page,
            int size,
            String sortKey,
            Sort.Direction direction) {

        return Mono.defer(() -> {
            if (category == null || category.isBlank()) {
                throw new IllegalArgumentException(
                        "category is required");
            }

            Pageable pageable = createPageable(
                    page, size, sortKey, direction);

            return products
                    .findByCategoryAndActiveTrue(category, pageable)
                    .map(ProductView::from)
                    .collectList()
                    .flatMap(content -> products
                            .countByCategoryAndActiveTrue(category)
                            .<Page<ProductView>>map(total ->
                                    new PageImpl<>(
                                            content,
                                            pageable,
                                            total)));
        });
    }

    private Pageable createPageable(
            int page,
            int size,
            String sortKey,
            Sort.Direction direction) {

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "page must be non-negative and size must be 1..100");
        }

        Objects.requireNonNull(direction, "direction");

        String property = switch (
                sortKey == null ? "createdAt" : sortKey) {
            case "createdAt" -> "createdAt";
            case "price" -> "price";
            default -> throw new IllegalArgumentException(
                    "Unsupported sort key");
        };

        Sort sort = Sort.by(direction, property)
                .and(Sort.by(direction, "id"));

        return PageRequest.of(page, size, sort);
    }
}
~~~

The limit of 100 is an illustrative endpoint policy, not a global Spring Data limit.

`Mono.defer` places pipeline construction and validation at the time the publisher is subscribed to. The method does not call `subscribe()` or `block()` itself to fetch data.

`collectList()` here collects **the page content already bounded by the query**. It is not loading the entire repository and slicing in memory.

The code runs the count query after the content has been collected. This is a straightforward orchestration choice, not a guarantee that the two queries read the same snapshot.

## 8. Two Queries Can Observe Two Data States

Suppose:

~~~text
t0: content query fetches 20 products.
t1: another transaction inserts or deletes products.
t2: count query reads the new total.
~~~

Both content and total can be accurate for their respective reads without describing a single shared snapshot.

Reversing the order to count first, content second only flips the direction of the gap; it does not eliminate it.

If the API tolerates live-changing data and an approximate point-in-time total, document that contract. If a shared snapshot is required, inspect the store's transaction, isolation, or snapshot-read capabilities.

### 8.1. Having a Transaction Does Not Guarantee the Same Snapshot for Every Statement

Isolation level and database behavior determine what two statements inside a transaction see. Do not just add `@Transactional` and assume every read observes the exact same data version.

In a reactive application, you must also use compatible reactive transaction infrastructure and keep publishers within the proper pipeline/context. Opening an extra manual subscription can break the controlled boundary.

### 8.2. Mono.zip Does Not Turn Two Queries into One Atomic Query

An application can combine a content publisher and a count publisher using `Mono.zip`. That composition does not guarantee:

- Same transaction or same connection.
- Same snapshot.
- Truly parallel execution of both statements.
- That the driver permits concurrent commands on a single transactional connection.

When using a single connection inside a reactive transaction, verify the driver's scheduling capabilities. Do not use `zip` as a default trick expecting both speedup and consistency.

## 9. An Empty Page Does Not Mean Total Equals 0

A request with an offset beyond the end of the result set can receive empty content even though the dataset still contains many elements.

For example:

~~~text
total = 35
page  = 5
size  = 10
offset = 50
content = []
~~~

Returning a total of 0 merely because `content` is empty misrepresents the entire dataset.

This also matters when optimizing counts. There may be cases where total can be inferred from content and page position under a defined contract, but never apply an "empty page implies total 0" rule to all pages.

### 9.1. Do Not Mask Count Errors with a Fake Total

This pattern destroys the meaning of metadata:

~~~java
repository.countByCategoryAndActiveTrue(category)
        .onErrorReturn(0L);
~~~

If the count fails due to connectivity, permissions, or an invalid query, `0` is not the correct answer.

You can choose to fail responses requiring a total, or design a response type allowing total to be absent/unknown. Do not pretend the total is known by returning a convenient fallback.

## 10. Slice Can Eliminate the Need for a Full Count

If the UI only needs to know "is there a next page", a `Slice`-like contract may fit better than `Page`.

A common technique is to request one extra element:

~~~text
offset     = page × size
fetchLimit = size + 1

rows       = query(offset, fetchLimit)
hasNext    = rows.size > size
content    = first size elements, or fewer if data runs out
~~~

No total query is needed just to know whether a next slice exists at read time.

### 10.1. Pitfall of Changing Page Size to Fetch the Extra Element

Do not simply replace:

~~~java
PageRequest.of(page, size);
~~~

with:

~~~java
PageRequest.of(page, size + 1);
~~~

and assume the offset stays right.

For page 2, size 20:

~~~text
offset to preserve         = 2 × 20 = 40
offset after changing size = 2 × 21 = 42
~~~

If the query accepts offset and limit independently, you can keep offset 40 and fetch up to 21 rows. If using another abstraction to represent the request, verify that it genuinely preserves the offset rule.

### 10.2. Enforce Limits at the Store When Possible

A dialect-specific custom query can express the intent:

~~~sql
SELECT id, category, active, price, created_at
FROM product
WHERE category = :category
  AND active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT :fetchLimit OFFSET :offset
~~~

This is a SQL pattern for a dialect with matching syntax, not a portable query for every backend. Binding limit/offset and mapping results must follow the API of the module and driver in use.

After collecting up to `size + 1` rows, the application can construct `SliceImpl` with the original pageable and the computed `hasNext`.

`Slice` reduces the need for counts, but does not eliminate high-offset cost or data changes between requests.

## 11. Paging in Flux Is Not Always Database Paging

The following snippets must be understood accurately:

~~~java
repository.findAll()
        .skip(offset)
        .take(size);
~~~

~~~java
repository.findAll()
        .sort(comparator)
        .skip(offset)
        .take(size);
~~~

`skip`, `take`, and `sort` here are operators on the result stream. Do not assume they are reverse-translated into `OFFSET`, `LIMIT`, and `ORDER BY` on the source query.

In particular, sorting on `Flux` must buffer data to sort with the comparator. It differs from passing a `Sort` request that the module translates into a store query.

Backpressure can pace demand and reception according to driver capabilities. It does not replace predicates, indexes, or logical query limits.

If an endpoint needs only a small window of a large dataset, prefer pushing predicates, sorting, and limits into the store-executed query.

## 12. Large Offsets May Require a Different Access Pattern

Even when returning only 20 elements, a query at a very large offset may have to skip many rows or perform substantial work at the store.

If you only need to advance sequentially in a deterministic order, consider keyset/cursor pagination per backend capabilities.

For example, ordering descending by `created_at` and then `id`, the next query can follow this idea:

~~~sql
SELECT id, category, active, price, created_at
FROM product
WHERE category = :category
  AND active = TRUE
  AND (
       created_at < :lastCreatedAt
       OR (created_at = :lastCreatedAt AND id < :lastId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :fetchLimit
~~~

The example assumes the sort keys have compatible comparison rules and no unhandled nulls. For different sort orders, the cursor predicate must change accordingly.

A cursor must preserve sufficient tie-breaker keys, relevant filters, and API validation rules. It does not automatically provide total page counts or arbitrary page-number jumps.

Commons scrolling abstractions, if used, must still be checked against module implementation support. Do not infer that because a cursor type exists, every store implements the same strategy.

## 13. Derived Queries and Hand-Written Queries Can Have Different Limits

A module may understand `Pageable` on derived queries yet not automatically inject paging or dynamic sorting into every user-written query string.

With `@Query`, custom repositories, or template APIs, determine:

1. Which special parameters are actually recognized.
2. Whether the query is rewritten by the framework.
3. Whether sorting is already in the query or appended by the framework.
4. Whether limit/offset must be bound explicitly or are applied by the module.
5. Whether count requires a separate query with equivalent logic.

Do not simply add `Pageable` to a method signature and assume an arbitrary SQL statement or document query is automatically paginated.

If dynamic sorting is built into hand-written queries, use a mapping of allowed expressions. Bound values and query column/expression names are handled differently; never concatenate raw unvalidated sort strings.

## 14. Comparing by Implementation Group

| Implementation Group | Right Questions to Ask |
| --- | --- |
| Spring Data Commons | Does the interface declare this capability, or only provide shared data types? |
| Spring Data R2DBC | How do derived queries, query strings, and the active dialect apply sort/limit/offset; how is count written? |
| Reactive MongoDB | How do query methods or templates apply sort, skip, and limit; does count use the same filter and appropriate count type? |
| Backends using paging state, such as Cassandra | Can it advance along the backend's paging state, or does it actually support arbitrary offset jumps? |
| Search modules or other backends | What contracts govern total metadata, total thresholds/accuracy, and dedicated result abstractions? |

These are points to verify, not a claim that every module has the same methods and return types.

For example, do not take SQL `LIMIT/OFFSET` capability as an assumption for a backend that paginates using continuation tokens or paging state. Likewise, do not treat a total returned by a search engine as an unconditionally exact count for every dataset.

When extending repositories or writing custom implementations, document the exact capabilities provided. Declaring a method with a familiar name on an interface does not grant the backend the corresponding capability.

## 15. Count and Sort Must Be Evaluated Alongside the Query Plan

A content page may be fast because an index satisfies the filter and sort, while the corresponding count still takes most of the response time.

Conversely, count may be fast while sorting by another field forces the content query to process a large amount of data.

In the product example, a composite index covering `category`, `active`, `createdAt`, and `id` may be a candidate to evaluate for that query shape. It is not a performance guarantee across all databases, data distributions, or sort orders.

Practical questions:

- Can an index serve the chosen predicates and sort order?
- How are page size and offset bounded?
- How much data does count scan, and can it be triggered too frequently?
- Is total genuinely needed on every request?
- As data grows, are `Slice` or cursor pagination needed?

If caching counts, the cache key must reflect the exact data scope, including tenant and relevant access conditions. Count caches must never leak or mix totals across user scopes.

## 16. Scenarios to Verify

The following table lists test design criteria, not a report of tests executed on a specific version or database:

| Scenario | Outcome to Observe |
| --- | --- |
| Query an active category | Content and count use the same predicate |
| Multiple categories and inactive data exist | Total is not taken from a full-repository count |
| First page has no data | Metadata accurately reflects the empty result set |
| Offset exceeds end of result set | Empty content does not turn total into 0 |
| Multiple rows share primary sort key | Tie-breaker key produces deterministic order per contract |
| Page size is 0, negative, or exceeds limit | Rejected before executing an invalid query |
| Disallowed sort key | Does not become an arbitrary query |
| Count produces an error | Does not silently return a fake total |
| Concurrent writes between content and count | Behavior matches the chosen consistency contract |
| Slice fetches one extra element | Preserves original offset and computes `hasNext` accurately |
| Custom query accepts Pageable | Confirm limit/offset/sort are actually applied |
| Switching modules or dialects | Re-verify supported return types and special parameters |

Unit tests with a mocked repository can verify that a service passes the same category or rejects invalid sort keys. They are not sufficient to prove the module translated `Pageable` into the right query or that the database uses an efficient query plan.

For repository query capabilities, verify against a real store/driver. For reactive pipelines, distinguish creating the publisher from subscribing and completing processing.

## 17. Interpretations to Avoid

**"Having Pageable always gives you Page."**

`Pageable` may control only the content portion. Total metadata requires a separate source per the implementation contract.

**"Changing Page to Mono<Page> gives automatic reactive pagination."**

Wrapper types do not make query factories support that return type automatically. A service can assemble a `Page` itself, whereas repository-generated queries must follow module capabilities.

**"Flux.count is always a database COUNT."**

It is an operator counting elements emitted by the stream. A repository count query is a different execution path.

**"With reactive, slow counts do not matter."**

The I/O model does not eliminate query execution cost at the backend.

**"Flux sorting and query Sort are the same thing."**

One processes the stream in the application; the other can be executed by the store. Where sorting runs determines how much data is read and how much memory is needed.

**"Running content and count with zip is always more consistent."**

`zip` combines publisher results; it does not provide transactions, snapshots, or concurrent multi-statement execution on a single connection.

## 18. Self-Check Questions

1. Why might a method returning `Flux<Product>` and accepting `Pageable` not provide a total?
2. When is `Mono<Page<ProductView>>` a valid result constructed by a service, yet not a return type automatically supported by a module's query method?
3. Why can `repository.count()` be wrong when used alongside a query filtered by tenant, category, or status?
4. Which dataset does `Flux.count()` after a paginated query actually count?
5. Why add a tie-breaker key to `Sort` when multiple rows share the same timestamp?
6. What goes wrong if you change size from 20 to 21 while keeping the same page number to fetch the extra element for a `Slice`?
7. Why does an empty page at a large offset not prove the entire result set is empty?
8. Which assumptions must be re-checked when moving from R2DBC to another reactive store?

Reactive pagination design must start from repository and backend capabilities: define the content query, the source of total if needed, ordering, and consistency boundaries. Commons abstractions help express that contract; they do not replace store-level implementation and verification.