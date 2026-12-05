# Pageable.unpaged and the Sort Variant by Version

In the **Pagination** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), a `Pageable` parameter does not always have to describe a page with a page number and size. It can also express a request **not to apply pagination through this parameter** using `Pageable.unpaged()`.

Starting in Spring Data Commons 3.2, `Pageable.unpaged(Sort)` was added to carry sort ordering while still declaring no page range. This lesson distinguishes the two variants, version-specific usage, and what must remain accurate when a repository or adapter accepts both paged and unpaged requests.

Commons provides the abstraction; the data store module decides how to execute the corresponding query. The examples assume the module supports the query method style and parameters illustrated.

## 1. What Does Unpaged Express?

Example:

```java
import org.springframework.data.domain.Pageable;

Pageable request = Pageable.unpaged();
```

This object has:

```text
isPaged()   = false
isUnpaged() = true
```

The meaning is not to apply a fetch range by page number/page size through `Pageable`.

It does not automatically do the following:

- Drop the query's business conditions.
- Switch the repository to reading a different table or collection.
- Remove a limit declared elsewhere in the query.
- Guarantee the data source is small.
- Turn the result into a streaming flow.

If the query filters by tenant and status, those conditions remain in effect when passing unpaged.

Unpaged should be read as a mode of the data-fetching request, not another name for "first page".

## 2. Parameterless Unpaged Carries No Dynamic Sort

With:

```java
Pageable request = Pageable.unpaged();
```

`request.getSort()` represents `Sort.unsorted()`.

You can observe:

```java
System.out.println(request.isUnpaged());        // true
System.out.println(request.getSort().isSorted()); // false
```

This indicates the request carries no dynamic sort requirement. A static order in the method name or declared query may still exist.

For example, a method with `OrderByCreatedAtDesc` does not lose its static ordering just because the caller passes parameterless unpaged.

Nor should you infer that "unsorted" means the store must return insertion order. If ordering is part of the business contract, express it using a mechanism supported by the module.

## 3. The unpaged(Sort) Variant Since Commons 3.2

Example:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort order = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

Pageable request = Pageable.unpaged(order);
```

The object is still unpaged:

```text
isPaged()   = false
isUnpaged() = true
getSort()   = createdAt DESC, id DESC
```

Sorting and pagination are two separate dimensions of information. Having an ordering does not require having a page size.

The API marks `Since: 3.2` for the overload taking `Sort`. The `Sort` parameter must not be null; when no ordering is needed, use `Sort.unsorted()`. See [Pageable API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Pageable.html).

Illustrative version table:

| Spring Data Commons | unpaged() | unpaged(Sort) |
| --- | --- | --- |
| 3.1.x | Has parameterless form. | Does not yet have this overload. |
| From 3.2 | Has parameterless form. | Has form carrying Sort. |

You can cross-check the source [Pageable at tag 3.1.0](https://github.com/spring-projects/spring-data-commons/blob/3.1.0/src/main/java/org/springframework/data/domain/Pageable.java) and [Pageable at tag 3.2.0](https://github.com/spring-projects/spring-data-commons/blob/3.2.0/src/main/java/org/springframework/data/domain/Pageable.java).

This milestone refers to the Spring Data Commons artifact version. Do not infer API availability solely from the version number of Java, Spring Framework, or another Spring dependency.

## 4. Repository Example Using the Same Criteria for Both Modes

Suppose the `Ticket` model has:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier. |
| `tenantId` | `String` | Tenant owning the ticket. |
| `status` | `TicketStatus` | For example OPEN or CLOSED. |
| `createdAt` | `Instant` | Creation timestamp. |

Mapping and store configuration are prepared separately.

```java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.CrudRepository;

public interface TicketRepository extends CrudRepository<Ticket, Long> {

    List<Ticket> findByTenantIdAndStatus(
        String tenantId,
        TicketStatus status,
        Pageable pageable
    );

    List<Ticket> findByTenantIdAndStatus(
        String tenantId,
        TicketStatus status,
        Sort sort
    );
}
```

On Commons 3.2 and later, callers can use the `Pageable` overload:

```java
Sort order = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

List<Ticket> tickets = repository.findByTenantIdAndStatus(
    "ACME",
    TicketStatus.OPEN,
    Pageable.unpaged(order)
);
```

The conditions remain tenant `ACME` and status `OPEN`. The request asks for ordering without setting a page range.

When wanting to fetch a page:

```java
import org.springframework.data.domain.PageRequest;

List<Ticket> firstPage = repository.findByTenantIdAndStatus(
    "ACME",
    TicketStatus.OPEN,
    PageRequest.of(0, 20, order)
);
```

The two calls differ in result retrieval mode, not in filter conditions.

Verify that the actual module and query path apply `Sort` in unpaged mode according to the contract. Successfully creating the `Pageable` object only proves the metadata was expressed.

## 5. Do Not Read Page Number, Page Size, or Offset of Unpaged

A common pitfall is generic handling code unconditionally calling:

```java
request.getPageNumber();
request.getPageSize();
request.getOffset();
```

For standard unpaged objects, these APIs throw `UnsupportedOperationException`. They do not return 0, an infinite size, or a sentinel value for the caller to interpret.

Operation groups to separate:

| Operation | When request is unpaged |
| --- | --- |
| `isPaged()`, `isUnpaged()` | Use to branch on mode. |
| `getSort()` | Readable; unpaged can still carry Sort. |
| `getPageNumber()` | No page number to read under this contract. |
| `getPageSize()` | No page size to read. |
| `getOffset()` | No page offset to read. |

The reference implementation can be seen at [Unpaged at Commons tag 3.2.0](https://github.com/spring-projects/spring-data-commons/blob/3.2.0/src/main/java/org/springframework/data/domain/Unpaged.java).

A metadata-reading helper can be written as:

```java
import java.util.Objects;

import org.springframework.data.domain.Pageable;

static String describe(Pageable request) {
    Objects.requireNonNull(request, "request");

    String sort = request.getSort().toString();

    if (request.isUnpaged()) {
        return "unpaged; sort=" + sort;
    }

    return String.format(
        "page=%d; size=%d; offset=%d; sort=%s",
        request.getPageNumber(),
        request.getPageSize(),
        request.getOffset(),
        sort
    );
}
```

The unpaged branch is handled before accessing page parameters. This principle also applies to logging, tracing, and custom repositories.

Do not cast every `Pageable` to `PageRequest`. The object returned from `unpaged(...)` implements the same interface, but is not a `PageRequest` with a special size.

## 6. toOptional Can Lose Sort If Used for the Wrong Purpose

`Pageable.toOptional()` returns an empty `Optional` when the request is unpaged, even if unpaged carries a `Sort`.

Therefore, the following snippet can lose ordering:

```java
Sort extracted = request.toOptional()
    .map(Pageable::getSort)
    .orElse(Sort.unsorted());
```

With `Pageable.unpaged(order)`, the `map` branch does not run and `extracted` becomes unsorted.

If you only need to read the ordering, use:

```java
Sort extracted = request.getSort();
```

If you need a fallback order when no sort is present:

```java
Sort fallback = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

Sort effective = request.getSortOr(fallback);
```

`getSortOr` only returns an appropriate `Sort`; it does not modify the original request. To place the new ordering into an unpaged request on API 3.2+, create the corresponding request:

```java
Pageable effectiveRequest = Pageable.unpaged(effective);
```

The proper way to read this is:

```text
Optional empty: there is no pagination mode to express via this conversion.
Does not mean: the request object has no other useful information.
```

The behavior of `toOptional()` and the factories is in [Pageable 3.2.0 source](https://github.com/spring-projects/spring-data-commons/blob/3.2.0/src/main/java/org/springframework/data/domain/Pageable.java).

## 7. Versions Without unpaged(Sort): Use an Appropriate Sort Contract

If the project uses Commons 3.1.x, the call:

```java
Pageable.unpaged(order);
```

has no corresponding overload to compile.

With a repository that already has a query method form taking `Sort` directly, you can write:

```java
List<Ticket> tickets = repository.findByTenantIdAndStatus(
    "ACME",
    TicketStatus.OPEN,
    order
);
```

This is an unpaged, ordered call according to the module's query method capabilities. It does not need to simulate a page with a huge size.

The two overloads in the earlier repository share the same business criteria, except one takes `Pageable` and the other takes `Sort`. Do not merge them into a signature like:

```java
// Invalid as a query method of the repository infrastructure.
List<Ticket> findByTenantIdAndStatus(
    String tenantId,
    TicketStatus status,
    Pageable pageable,
    Sort sort
);
```

`Pageable` already carries `Sort` information; combining `Pageable` and a separate `Sort` in the same query method is mutually exclusive. Special parameter rules and `Sort`-accepting query forms are described in [Spring Data Commons — Paging, Sorting and Limiting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.special-parameters).

### Distinguishing Compile Errors and Runtime Errors Caused by Dependencies

| Symptom | What to check |
| --- | --- |
| IDE/compiler cannot find unpaged(Sort) | Does the Commons version on the compile classpath have this API. |
| Code built fine, but runtime throws NoSuchMethodError on overload | Does the Commons artifact loaded at runtime match the build-time API. |
| Factory creates fine, yet query does not preserve ordering | The module's processing path, version, and actual query. |

When using dependency management or a BOM, keep compatible version sets. Do not treat swapping a single Commons JAR as a way to upgrade all capabilities of a store module.

## 8. A Very Large Page Is Still Paged

Example:

```java
Pageable request = PageRequest.of(
    0,
    Integer.MAX_VALUE,
    order
);
```

The object above still has `isPaged() == true`. It has a page number, page size, and a finite declared limit.

Comparison:

| Request | Mode | Fetch range |
| --- | --- | --- |
| `Pageable.unpaged()` | Unpaged. | No page range via Pageable. |
| `Pageable.unpaged(order)` | Unpaged, with Sort. | No page range via Pageable. |
| `PageRequest.of(0, 20, order)` | Paged. | First page, at most 20 elements. |
| `PageRequest.of(0, Integer.MAX_VALUE, order)` | Paged. | One page with a very large finite size. |

Using a very large page size can produce limiting behavior and metadata different from unpaged, while still potentially causing the application to load large amounts of data.

Similarly, `Pageable.ofSize(20)` creates a first-page request of size 20. It is not a way to create an unpaged request.

## 9. Unpaged Does Not Remove Other Query Limits

Example of a derived query method by name:

```java
List<Ticket> findTop100ByTenantIdOrderByCreatedAtDescIdDesc(
    String tenantId,
    Pageable pageable
);
```

In modules supporting this construct, `Top100` already expresses the query's limit. Passing `Pageable.unpaged()` does not automatically remove that limit.

Similarly, declared queries or store APIs may have their own limits. Read the full query contract, not just the `Pageable` state.

Also distinguish:

- Parameterless unpaged carries no dynamic `Sort`.
- Static ordering inside the query may still be applied.
- Having no page range does not mean having no filter conditions.
- Having no page range does not guarantee the result contains every record in the entire database.

If all business-matching elements must be retrieved, clarify both the filters and any remaining limits.

## 10. Return Type Does Not Automatically Re-Enable Pagination

A query method may return `List` or `Page` depending on the contract supported by the module.

With `List` and an unpaged request, the application may receive the entire matching set if no other limits exist. That can significantly increase the amount of data materialized in memory.

With a query method returning `Page<Ticket>`, passing unpaged does not automatically turn the request into a `PageRequest` with a default size. `Page` is the result-wrapping type; `Pageable` is the request controlling how results are fetched.

When using `Page`, read metadata from the result per `Page`'s contract. Do not go back and call `getPageSize()` on the unpaged request to calculate total pages yourself.

Nor should you claim every query returning `Page` with unpaged always issues the same number of count statements. Execution depends on module, query, and version; observe actual queries if that cost matters.

If the use case only needs an unpaged list, a `List` contract with `Sort` or unpaged with `Sort` is often easier to read than generating unnecessary pagination metadata.

## 11. A Mode-Selecting Factory Can Keep Policy Explicit

The following example uses API from Commons 3.2:

```java
import java.util.Objects;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

static Pageable createRequest(
    boolean paginationEnabled,
    int page,
    int size,
    Sort sort
) {
    Objects.requireNonNull(sort, "sort");

    if (!paginationEnabled) {
        return Pageable.unpaged(sort);
    }

    if (page < 0) {
        throw new IllegalArgumentException("page must be non-negative");
    }

    if (size < 1 || size > 200) {
        throw new IllegalArgumentException("size must be between 1 and 200");
    }

    return PageRequest.of(page, size, sort);
}
```

Contract of the helper:

- `Sort` is always preserved in both modes.
- `page` and `size` are only used and validated when pagination is enabled.
- The limit of 200 is an illustrative application policy, not a Commons default.
- Unpaged mode is not replaced with a fake page size.

If product requirements demand rejecting `page`/`size` parameters when unpaged is selected, add that validation policy at the request-receiving boundary. Either approach should be clearly documented; the helper above chooses to ignore the two numbers in the unpaged branch.

Do not assume a UI or HTTP parameter named "unpaged" will automatically be converted into this request by every resolver. Providing that mode belongs to the application's contract.

## 12. Choosing Unpaged by Data Scale and Consumption Pattern

Some suitable use cases to consider:

| Need | Selection direction |
| --- | --- |
| Reference lists or datasets already tightly bounded by business rules | Unpaged can be used when scale is appropriate. |
| Want no pagination yet still need ordering | `unpaged(Sort)` from 3.2, or a query accepting `Sort` directly when suitable. |
| Large dataset needing incremental traversal | Consider `Slice`, scrolling, or partial reading mechanisms of the module. |
| Need streaming processing | Choose a streaming API supported by the module and manage resources. |
| UI needs totals and page navigation | Keep a pagination contract that meets that need. |

Unpaged does not create a cursor, does not pick indexes for you, and does not guarantee bounded memory usage. The store may have to sort a large dataset before the application receives results.

When providing export functionality, define the data scope and consumption model. Dropping pagination on a `List`-returning query can drastically alter how much data is held in a single call.

## 13. Practice Comparing Requests

Suppose fixed data, timestamps on the same day and timezone:

| id | tenantId | status | createdAt |
| --- | --- | --- | --- |
| 101 | ACME | OPEN | 10:00 |
| 102 | ACME | OPEN | 10:02 |
| 103 | ACME | CLOSED | 10:03 |
| 104 | OTHER | OPEN | 10:04 |
| 105 | ACME | OPEN | 10:02 |
| 106 | ACME | OPEN | 09:59 |

Using conditions tenant `ACME`, status `OPEN`, with:

```java
Sort order = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);
```

Expectations, when the module fulfills the contract properly:

| Request | Expected content |
| --- | --- |
| `PageRequest.of(0, 2, order)` | IDs 105, 102. |
| `PageRequest.of(1, 2, order)` | IDs 101, 106. |
| `Pageable.unpaged(order)` | IDs 105, 102, 101, 106. |
| `Pageable.unpaged()` | Same four matching tickets; request does not dictate dynamic order. |

Tickets 103 and 104 are still excluded in unpaged mode because business conditions are not dropped.

Additional checks on metadata and execution path:

1. Do both unpaged variants have `isPaged` equal to false?
2. Is `Sort` still intact after passing through helpers or adapters?
3. Does any place read page size or offset before checking the mode?
4. Does any logic use `toOptional` and accidentally lose `Sort`?
5. Does the API exist on the exact Commons version built and run?
6. Does the actual query remove the `Pageable` limit while preserving filters and ordering?

When changing versions or store modules, re-verify these points against the exact application configuration. The contract to preserve is the result-fetching mode, business criteria, and published ordering.
