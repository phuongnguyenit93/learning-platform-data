# Business Parameters and Special Parameters Such as `Pageable` or `Sort`

In the **Query Strategies** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson explains how a query method receives business conditions alongside pagination and sorting directives. This is the foundation for designing repositories with clear signatures and choosing the right result type.

Commons defines the shared abstractions; modules such as JPA or MongoDB decide how to translate them into operations against the data store. The main examples below use imperative repositories. Support for query methods, return types, and execution still depends on the module you use.

## 1. Two Parameter Groups with Two Distinct Responsibilities

Suppose a support screen needs to find open tickets in the `SUPPORT` queue, display 20 tickets per page, and prioritize newly created tickets.

The requirement can be split into:

| Component | Illustrative Value | Responsibility |
| --- | --- | --- |
| Status | `OPEN` | Include only tickets matching this status. |
| Queue | `SUPPORT` | Include only tickets belonging to this queue. |
| Page and size | Page index 0, up to 20 elements | Select a slice of results. |
| Ordering | `createdAt DESC, id DESC` | Determine ordering before slicing. |

The first two rows are **business parameters**, typically bound into query conditions. The last two rows are expressed via **special parameters** recognized by the infrastructure.

Example signature:

```java
Page<Ticket> findByStatusAndQueueCode(
    TicketStatus status,
    String queueCode,
    Pageable pageable
);
```

In this signature, `status` and `queueCode` correspond to the two conditions in the method name. `pageable` does not represent a third condition named "pageable".

Spring Data Commons models this distinction through parameter metadata; the bindable parameter set excludes parameters recognized as special. Do not count the total number of Java parameters and assume the query must have that exact number of filter values. See [API Parameters](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/Parameters.html).

## 2. Recognized by Parameter Type, Not Variable Name

The key imports in this lesson are:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
```

A Java variable named `pageable` of type `String` does not become a pagination request. Likewise, a string named `sort` does not turn into a sorting object on its own.

Read a signature in two steps:

1. Identify the special types recognized by Spring Data and the module.
2. Match the remaining business parameters against the query's conditions.

For example:

```java
List<Ticket> findByQueueCode(String queueCode, Sort order);
```

The variable name `order` does not strip `Sort` of its role. Conversely:

```java
// Not a valid signature for enabling dynamic sorting.
List<Ticket> findByQueueCode(String queueCode, String sort);
```

In a regular derived query, the second string is an extra bindable parameter beyond the `QueueCode` condition. Renaming the variable does not fix the problem; you must change the method contract to the right parameter type.

Also, do not add two parameters `int page, int size` to a query method expecting the framework to assemble them into a `Pageable`. The service layer may accept those two numbers, but it should construct the pagination object before calling the repository.

## 3. A Repository Illustrating Common Forms

Assume the `Ticket` model is mapped per the module, with these properties:

| Java Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier. |
| `status` | `TicketStatus` | E.g., `OPEN`, `CLOSED`. |
| `queueCode` | `String` | Queue code. |
| `createdAt` | `Instant` | Creation timestamp. |

The repository below only illustrates query contracts; data store configuration and `Ticket` mappings are prepared separately:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.CrudRepository;

public interface TicketRepository extends CrudRepository<Ticket, Long> {

    Page<Ticket> findByStatusAndQueueCode(
        TicketStatus status,
        String queueCode,
        Pageable pageable
    );

    Slice<Ticket> findByStatus(
        TicketStatus status,
        Pageable pageable
    );

    List<Ticket> findByQueueCode(
        String queueCode,
        Sort sort
    );

    List<Ticket> findByQueueCode(
        String queueCode,
        Pageable pageable
    );
}
```

The last two overloads share the same business condition yet serve two needs: sorting the result set, or taking a slice of results. Do not pick the `Sort` overload when the actual requirement is limiting to 20 tickets; `Sort` by itself carries no page size.

Extending `CrudRepository` provides base CRUD operations. Custom-declared query methods still need to be resolved by the module under the active query lookup strategy.

## 4. `Sort` Describes Order, Without Limiting Count

Creating a newest-first ordering:

```java
import org.springframework.data.domain.Sort;

Sort newestFirst = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

List<Ticket> tickets =
    repository.findByQueueCode("SUPPORT", newestFirst);
```

In this example:

- `queueCode` determines which tickets are selected.
- `createdAt DESC` puts newer tickets first.
- `id DESC` breaks ties when multiple tickets share the same creation timestamp.

`Sort` holds sorting directives. Operations such as `and(...)` return a new combined object, so make sure to capture the return value. See [API Sort](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.html).

Example of a caller-side mistake:

```java
Sort sort = Sort.by("createdAt").descending();

// The combined value is discarded.
sort.and(Sort.by("id").descending());
```

Correct way:

```java
Sort sort = Sort.by("createdAt").descending()
    .and(Sort.by("id").descending());
```

In derived queries based on this model, use the property name `createdAt`, rather than assuming SQL column names like `created_at`. With declared queries, aliases and sort expressions may follow module-specific rules.

Without another limit, a method returning `List` and accepting only `Sort` can fetch the entire matching set. A sorted list can still be too large to load into memory.

## 5. `Pageable` Combines a Result Range and `Sort`

`Pageable` is the abstraction describing a pagination request, containing page number, page size, and sort order. `PageRequest` is a commonly used implementation. See [API Pageable](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Pageable.html).

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

Pageable request = PageRequest.of(0, 20, sort);

Page<Ticket> page = repository.findByStatusAndQueueCode(
    TicketStatus.OPEN,
    "SUPPORT",
    request
);
```

With `PageRequest`, page indices start at 0. The index must be non-negative; page size must be greater than 0. The first argument is the page number, not the number of records to skip. See [API PageRequest](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/PageRequest.html).

Examples:

| Request | Meaning in the Offset Model |
| --- | --- |
| `PageRequest.of(0, 20, sort)` | Starts at offset 0. |
| `PageRequest.of(1, 20, sort)` | Starts at offset 20. |
| `PageRequest.of(2, 20, sort)` | Starts at offset 40. |

The formula for a paged request is:

```text
offset = page index × page size
```

A page requesting 20 elements may return fewer than 20, or zero elements. That is the maximum size of the slice, not a guarantee that enough data exists.

Mental model for the invocation above:

```text
Ticket
  -> filter status = OPEN and queueCode = SUPPORT
  -> sort createdAt descending, id descending
  -> take slice starting from offset 0, at most 20 elements
  -> package result according to return type
```

This is a semantic model; it does not mean the application must load all tickets and filter, sort, and slice in Java.

## 6. The Return Type Determines What Extra Information Is Fetched

Having a `Pageable` parameter is not enough to know whether the result carries a total element count. You must also read the return type.

### 6.1. `Page`: Content Plus Total Count

`Page<T>` extends `Slice<T>` and adds total element count and total page count. See [API Page](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html).

```java
List<Ticket> content = page.getContent();

int requestedSize = page.getSize();
int returnedCount = page.getNumberOfElements();

long totalMatches = page.getTotalElements();
int totalPages = page.getTotalPages();
```

In an admin screen use case, `totalMatches` powers "1,240 matching tickets", whereas `returnedCount` counts only the tickets on the currently displayed page.

To supply the total count, infrastructure usually needs an extra count query. Do not claim every `Page` call always issues exactly two queries; in some cases the total can be inferred from the results or optimized depending on the module. The design point to remember is that requesting a total count can incur extra cost.

### 6.2. `Slice`: Content Plus Knowledge of Whether More Follows

`Slice<T>` provides the content, position info, and navigation helpers such as `hasNext()` and `nextPageable()`, without `Page`'s total-element contract. See [API Slice](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Slice.html).

Example for a screen with only a "Load more" button:

```java
Slice<Ticket> slice = repository.findByStatus(
    TicketStatus.OPEN,
    PageRequest.of(0, 20, sort)
);

display(slice.getContent());

if (slice.hasNext()) {
    Pageable nextRequest = slice.nextPageable();
    // Use nextRequest when the user asks to load more.
}
```

`display(...)` stands for the application's rendering code. Check `hasNext()` before deciding to request the next slice.

A common execution technique fetches one extra element to detect whether more results remain. Fetching an extra element to determine `hasNext` does not mean the UI should display 21 tickets when the requested size is 20.

### 6.3. `List` Combined with `Pageable`: Fetch Only the Slice Content

```java
List<Ticket> batch = repository.findByQueueCode(
    "SUPPORT",
    PageRequest.of(0, 20, sort)
);
```

In this form, infrastructure applies the slice range without producing `Page`'s total metadata. Returning a plain `List` does not provide `hasNext()`.

Do not conclude "there is a next page" just because `batch.size() == 20`: there might be exactly 20 matching tickets in total. If the UI needs a signal for remaining data, use `Slice` rather than guessing.

| Application Need | Suitable Result Shape to Consider |
| --- | --- |
| Display total count and page count | `Page<T>` with `Pageable`. |
| Step through batches, knowing if more remains | `Slice<T>` with `Pageable`. |
| Only need the content of one slice | `List<T>` with `Pageable`. |
| Only need ordering, with result scale already bounded | `List<T>` with `Sort`. |

Query method shapes and counting costs are covered in [Spring Data Commons — Paging, Iterating Large Results, Sorting & Limiting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.special-parameters).

## 7. Do Not Pass `null` to Mean "Not Applied"

Use objects that express the intent explicitly:

```java
List<Ticket> unsorted =
    repository.findByQueueCode("SUPPORT", Sort.unsorted());

List<Ticket> unpaged =
    repository.findByQueueCode("SUPPORT", Pageable.unpaged());
```

Query method APIs taking `Sort` or `Pageable` require non-null values; see [Commons special parameter rules](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.special-parameters).

`unsorted()` expresses no additional dynamic sort directive; it does not promise the data store will return rows in insertion order. A static sort inside the query may still apply.

`unpaged()` expresses no pagination; it does not mean "fetch the first page". In the queue example, calling unpaged on a queue with millions of tickets can drastically change the amount of data fetched.

When building a helper that accepts any `Pageable`, check `isPaged()` before reading page number, size, or offset. An unpaged instance does not provide those values under the same contract as a paged request. See [API Pageable](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Pageable.html).

A `null` business parameter is a different matter: its meaning depends on the query kind, annotations, and module. Do not infer from special-parameter rules that `status = null` automatically means "skip the status filter".

## 8. Signatures to Avoid

### 8.1. Accepting Both `Pageable` and `Sort`

```java
// Invalid for a repository-infrastructure query method.
Page<Ticket> findByStatus(
    TicketStatus status,
    Pageable pageable,
    Sort sort
);
```

`Pageable` already contains `Sort`. Put the ordering inside the page request:

```java
Pageable request = PageRequest.of(0, 20, sort);
```

### 8.2. Repeating the Same Special Parameter Type

```java
// Do not use two Sort parameters to express primary and secondary order.
List<Ticket> findByQueueCode(
    String queueCode,
    Sort primary,
    Sort secondary
);
```

Combine the orderings into a single `Sort` before calling. Likewise, do not use two `Pageable` parameters to describe two result ranges in the same query method.

In APIs supporting `Limit`, also do not combine `Pageable` with `Limit` in one query method, since the page request already carries a size limit.

Mutually exclusive combinations and non-repetition rules for special parameters are listed in [Commons documentation on special parameters](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.special-parameters).

These rules apply to query methods handled by repository infrastructure. A method in a custom fragment with its own body must fulfill whatever contract it publishes; merely accepting `Pageable` does not make custom code paginated automatically.

## 9. With Declared Queries, Still Separate Conditions from Execution Control

The query lookup strategy determines the source of the query definition. Whether a query is derived from the name or taken from a declaration does not turn `Pageable` into a business value.

The example below is **specific to Spring Data JPA**, assuming `Ticket` is the entity name and JPA repositories are configured:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

// Place this method inside the JPA repository interface for Ticket.
@Query(
    value = "select t from Ticket t "
        + "where t.status = :status and t.queueCode = :queue",
    countQuery = "select count(t) from Ticket t "
        + "where t.status = :status and t.queueCode = :queue"
)
Page<Ticket> findQueueTickets(
    @Param("status") TicketStatus status,
    @Param("queue") String queueCode,
    Pageable pageable
);
```

The two named parameters in JPQL take the two business values. Do not add `:pageable` or `:sort` into the condition to bind the control object itself. The data query and the count query must describe the same set of tickets being counted.

The example writes `countQuery` explicitly to show the responsibility of both queries; that does not mean every simple JPQL query must declare one. For complex queries—especially native queries—whether counts can be derived and dynamic sorting applied depends on the query shape and module. See [Spring Data JPA — Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

Do not copy `org.springframework.data.jpa.repository.Query` to a MongoDB repository just because both use Commons. Query language, mapping, and support belong to each specific module.

## 10. Normalizing Inputs Before Calling the Repository

The service layer should translate UI requests into an explicit repository contract. The following example caps page size and restricts allowed sort keys for the screen:

```java
import java.util.Objects;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

static Pageable buildRequest(
    int page,
    int size,
    String sortKey,
    boolean descending
) {
    if (page < 0) {
        throw new IllegalArgumentException("page must be non-negative");
    }
    if (size < 1 || size > 100) {
        throw new IllegalArgumentException("size must be between 1 and 100");
    }

    Objects.requireNonNull(sortKey, "sortKey");

    String property = switch (sortKey) {
        case "created" -> "createdAt";
        case "id" -> "id";
        default -> throw new IllegalArgumentException("Unsupported sort key");
    };

    Sort.Direction direction = descending
        ? Sort.Direction.DESC
        : Sort.Direction.ASC;

    Sort order = Sort.by(direction, property);

    if (!property.equals("id")) {
        order = order.and(Sort.by(direction, "id"));
    }

    return PageRequest.of(page, size, order);
}
```

This is an example application policy, not a default Commons limit of 100. If the external API uses 1-based page numbers, convert and validate at the API boundary before calling the helper.

An allowlist of sort keys keeps the UI contract stable: externally it uses `created`, while the internal model uses `createdAt`. There is no need to expose every entity property.

This helper also does not replace authorization checks. For instance, if a user is only permitted to view a specific queue, the service must retrieve or verify the allowed `queueCode` and pass it as a business filter. Pagination and sorting provide no mechanism for restricting accessible data scope.

## 11. Deterministic Sorting and Offset Limitations

Suppose four tickets all have `createdAt = 10:00:00`. Sorting only by creation timestamp leaves the order among those four tickets undetermined. When fetching separate pages, the application should not rely on arbitrary ordering among equal values.

Adding a unique identifier as a secondary criterion establishes a total order over the dataset in question. In the example, `createdAt DESC, id DESC` resolves ties in timestamp.

However, a total order does not freeze data across multiple calls:

```text
Call 1: fetch page 0, size 2 -> tickets 105, 104.
Next: ticket 106 is added at the top.
Call 2: fetch page 1, size 2 -> tickets 104, 103.
```

Ticket 104 can appear again because offset positions shifted. This occurs when data changes between two requests. If the business case requires consistent traversal over mutating data, design an explicit anchor or a traversal mechanism suited to the module.

Similarly, requesting size 20 at a very deep offset does not guarantee the database only does work equivalent to reading 20 rows. When deep pagination becomes an issue, inspect the data store's execution strategy and query plan.

## 12. Mini Practice: Predicting Data and Metadata

Given the following fixed data; timestamps are on the same day and time zone:

| id | status | queueCode | createdAt |
| --- | --- | --- | --- |
| 105 | OPEN | SUPPORT | 10:05 |
| 104 | CLOSED | SUPPORT | 10:04 |
| 103 | OPEN | BILLING | 10:03 |
| 102 | OPEN | SUPPORT | 10:02 |
| 101 | OPEN | SUPPORT | 10:01 |

Execute:

```java
Sort order = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

Page<Ticket> result = repository.findByStatusAndQueueCode(
    TicketStatus.OPEN,
    "SUPPORT",
    PageRequest.of(0, 2, order)
);
```

Predicted results:

- Matching set consists of tickets 105, 102, 101.
- Page index 0 contains tickets 105 and 102.
- Current element count is 2; total matching elements is 3.
- Total pages is 2.
- The same condition with page index 1 will contain ticket 101.

Next, change the call to:

```java
List<Ticket> result = repository.findByQueueCode(
    "SUPPORT",
    PageRequest.of(0, 2, order)
);
```

This time ticket 104 is allowed to appear: the method filters only by queue, not status. The result is 105 and 104. `Pageable` does not carry over the `OPEN` condition from a previous call.

Next, call the `Sort` overload:

```java
List<Ticket> result =
    repository.findByQueueCode("SUPPORT", order);
```

The result includes 105, 104, 102, 101; this request has no two-element limit.

These three calls show the responsibilities to read from a signature: conditions live in the query and business parameters; range and ordering live in special control parameters; returned metadata depends on the return type.
