# Collections and Pages of Projections

In the **DTOs and Dynamic Projections** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), a projection defines the data of **a single element**, whereas `Collection`, `List`, `Slice`, or `Page` defines how **multiple elements** and accompanying metadata are organized.

A query returning `Page<TicketRow>` therefore has two contracts: each element is a `TicketRow` read model, and the overall result carries pagination information and totals. Picking the right element is not enough; the container must also fit the caller's needs.

This lesson uses a ticket list example. Concrete query declarations are illustrated with Spring Data JPA; Commons defines the general abstractions, while combining projection types and return types must be verified against the store module.

## 1. Separating element type from container

Suppose the `SupportTicket` domain is mapped with these properties:

| Property | Java type | Role |
| --- | --- | --- |
| `id` | `Long` | Unique identifier. |
| `tenantId` | `String` | Tenant owning the ticket. |
| `status` | `String` | For example, `OPEN` or `CLOSED`. |
| `title` | `String` | Display title. |
| `createdAt` | `Instant` | Creation timestamp, non-null in the example. |

An interface projection:

```java
import java.time.Instant;

public interface TicketView {

    Long getId();

    String getTitle();

    Instant getCreatedAt();
}
```

A record DTO for the same group of properties, using Java 17:

```java
package example.ticket.read;

import java.time.Instant;

public record TicketRow(
    Long id,
    String title,
    Instant createdAt
) {}
```

These two types differ in how elements are instantiated: interface projections are typically represented by proxies, while class-based projections are instantiated via constructors.

Both can serve as element types inside a module-supported container:

```text
List<TicketView>       -> list of interface projections
List<TicketRow>        -> list of DTOs
Page<TicketView>       -> page containing interface projections
Page<TicketRow>        -> page containing DTOs
```

Changing `List` to `Page` does not turn a DTO into an entity, nor does it give an interface projection extra domain properties.

## 2. Choosing Collection, List, Slice, or Page

| Return type | Has element data? | Knows whether more data follows? | Has total across whole dataset? |
| --- | --- | --- | --- |
| `Collection<P>` | Yes. | No separate pagination metadata. | No. |
| `List<P>` | Yes, as a list. | No separate pagination metadata. | No. |
| `List<P>` with `Pageable` parameter | Yes, within the range applied by the query. | No separate flag. | No. |
| `Slice<P>` | Yes, for a chunk of data. | Yes, via `hasNext()`. | No total-count contract. |
| `Page<P>` | Yes, for a page. | Yes. | Yes, via page metadata. |

Here `P` represents a projection type, not a special class you must declare.

The general list of return types and store-specific limits are documented in [Spring Data Commons: Repository Query Return Types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html).

A collection by itself does not limit the number of results. Without an appropriate condition or limit, a query can return all matching data.

`List` preserves the order of received elements, yet a deterministic query order still requires sorting. Do not rely on physical storage order or an incidental store ordering.

## 3. Declaring queries with the same projection but different contracts

Repository example for a module supporting the query forms below:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

public interface TicketReadRepository
        extends Repository<SupportTicket, Long> {

    List<TicketRow> findAllByTenantIdAndStatus(
        String tenantId,
        String status
    );

    List<TicketRow> findListByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable
    );

    Slice<TicketRow> findSliceByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable
    );

    Page<TicketRow> findPageByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable
    );

    Page<TicketView> findViewsByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable
    );
}
```

The example assumes `TicketRow` is imported from `example.ticket.read` and domain types reside in an appropriate package.

The `List`, `Slice`, `Page`, and `Views` parts in the method names here are descriptive words before `By`. It is the return type and parameters that determine the corresponding result-handling contract, not having the word "Page" in the name.

These are distinct query methods. Do not change the generic parameter of an inherited CRUD method and assume the repository will execute a new projection query.

With JPA, derived queries can use the return type to recognize interface or DTO projections. `TicketRow`'s constructor must match the selected data; do not cast entities to records in the caller.

## 4. Building Pageable with explicit bounds and ordering

A request for the first page of the 20 newest tickets:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable request = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<TicketRow> page =
    repository.findPageByTenantIdAndStatus(
        "ACME",
        "OPEN",
        request
    );
```

Per the [PageRequest API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/PageRequest.html), page numbers start at 0 and must not be negative; page size must be positive.

In the example:

- Page 0 corresponds to the first slice.
- Size 20 is the maximum expected number of elements on a full data page.
- Descending `createdAt` determines the primary order.
- Descending `id` breaks ties among tickets sharing the same creation timestamp.

Sort names are query/domain properties supported by the module, not automatically taken from a DTO's display label names. The example includes both `createdAt` and `id` in the projection so the ordering keys are also present in the read model.

`Pageable` already contains sorting. Do not add a separate `Sort` parameter to the same query to restate that ordering.

Ordering with a tie-breaking key makes result ordering deterministic when data does not change. It does not automatically create a snapshot across multiple calls while tickets are being added, deleted, or updated between pages.

## 5. Reading Page metadata accurately

Key methods:

| Method | Meaning |
| --- | --- |
| `getContent()` | List of elements on the current page. |
| `getNumber()` | Current page index, starting from 0. |
| `getSize()` | Requested page size / page capacity. |
| `getNumberOfElements()` | Actual number of elements present on this page. |
| `getTotalElements()` | Total matching elements per query contract. |
| `getTotalPages()` | Total number of pages. |
| `hasNext()` | Whether a next page exists according to metadata. |

Totals and page transformations are defined in the [Page API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html).

Assuming unchanged data, a query matching 53 tickets, and a page size of 20:

| Requested page | Elements on page | Total elements | Total pages |
| ---: | ---: | ---: | ---: |
| 0 | 20 | 53 | 3 |
| 1 | 20 | 53 | 3 |
| 2 | 13 | 53 | 3 |
| 3, out of range | 0 | 53 | 3 |

An empty page does not necessarily mean the whole query matched zero records. The caller may have requested an out-of-range position.

Do not use `page.getContent().size()` or `getNumberOfElements()` in place of the total result count. Also do not assume the final page must contain the full page size.

Metadata describes the dataset matching the query criteria, such as tenant `ACME` and status `OPEN`; it is not the total count of all tickets in the store.

## 6. Lighter projections do not automatically make count queries lighter

For `Page<P>`, besides the bounded content query, the infrastructure typically needs to determine the total element count, such as via a count query.

There are two separate pieces of work:

```text
Content query:
  select properties for the projection
  apply filters, ordering, and page range

Total count query:
  determine element count in the logical result set
  using the same business criteria
```

A projection can reduce the data per content element. It does not automatically eliminate the cost of counting, especially when filters, joins, or groupings are complex.

Do not assume every `Page` call always executes exactly two queries. Some execution paths can infer the total from result size and page info to skip counting. That optimization is described in [PageableExecutionUtils](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/support/PageableExecutionUtils.html).

If the caller only needs data within a range without a total count, `List<P>` with `Pageable` may suffice. If you need to know whether more data remains to load, consider `Slice<P>`. This distinction is covered in [Paging, Iterating Large Results, Sorting & Limiting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.special-parameters).

Choose the container based on the information actually required, rather than choosing `Page` just because a UI displays rows in batches.

## 7. JPA: content query and countQuery must share the same scope

An explicit declaration for the record DTO:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface JpaTicketPageRepository
        extends Repository<SupportTicket, Long> {

    @Query(
        value = """
            select new example.ticket.read.TicketRow(
                t.id, t.title, t.createdAt
            )
            from SupportTicket t
            where t.tenantId = :tenantId
              and t.status = :status
            """,
        countQuery = """
            select count(t)
            from SupportTicket t
            where t.tenantId = :tenantId
              and t.status = :status
            """
    )
    Page<TicketRow> findRows(
        @Param("tenantId") String tenantId,
        @Param("status") String status,
        Pageable pageable
    );
}
```

`SupportTicket` in the example is a JPA entity name. The constructor expression uses the record's fully qualified name and matching parameter order; that is JPA syntax, not a universal query syntax across all stores.

The meaning of the `countQuery` attribute is documented in the [Spring Data JPA Query API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/Query.html).

Invariants to preserve:

- Content and count use the same tenant filter.
- Content and count use the same status filter.
- Count is not limited to a single page size.
- The count must count the same logical result unit as the content.

Do not omit `status` from the count query merely because it does not appear in the DTO. An unprojected property can still be a selection predicate.

Do not place the DTO constructor expression into the count query as if it were an element to instantiate in order to count.

### When a query involves joins or distinct

Suppose a ticket has multiple labels. Joining to labels can produce multiple rows for the same ticket.

If content represents each ticket once, the content query and count query must maintain that same semantics, such as selecting and counting distinct appropriately. Do not assume `count(*)` over joined rows is always the ticket count.

Conversely, if content intentionally represents each ticket-label pair, the unit of counting is the result pair, not the root ticket.

Using a Java `Set` to deduplicate after querying cannot fix offsets and totals already computed over a different row set.

## 8. Page.map transforms element types while preserving page structure

When you already have a page and need a one-to-one mapping to another response model, use `map`:

```java
public record TicketCard(
    Long id,
    String label
) {}
```

```java
Page<TicketCard> cards = page.map(row ->
    new TicketCard(
        row.id(),
        "#" + row.id() + " " + row.title()
    )
);
```

One `TicketRow` element produces exactly one `TicketCard`. Page info and totals are carried forward per the standard page implementation; see how this works in [PageImpl.map, Commons 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/domain/PageImpl.java).

This transforms already-received results, not a new projection query. If the original page held broadly loaded entities, `map` does not make the preceding query select fewer columns.

The converter should use only available data. If each mapped item calls another repository, a seemingly simple type conversion can trigger many extra store round-trips.

Two different generic page types cannot be substituted via casting either:

```text
Page<SupportTicket>
    is not
Page<TicketRow>
```

Use a query returning the projection directly or an appropriate conversion function; do not hide the difference behind raw types and unchecked casts.

## 9. getContent, filter, and PageImpl can break the contract

### Taking content opts out of metadata

The following is valid if the caller only needs a list:

```java
List<TicketRow> rows = page.getContent();
```

However, that list carries no total count, page number, or next-page flag. If an API requires that metadata, return it alongside the list or preserve the appropriate page type.

### Filtering after pagination is not a new paginated query

Example of further filtering on already-received rows:

```java
List<TicketRow> visible = page.getContent()
    .stream()
    .filter(row -> row.title().startsWith("Support"))
    .toList();
```

Suppose the initial page had 20 rows and only 3 remain. You cannot conclude the entire query only had 3 matching rows or reuse the old total and call it the total of the filtered set.

If that condition is a screen selection criterion, push it into the content query and the corresponding total calculation.

`Page` also inherits several operations from `Streamable`; not all of those operations return a new `Page` with recomputed totals. Check the actual return type rather than inferring from a method name like `filter`.

### Do not use page element count as a fake total

An error-prone design:

```java
Page<TicketRow> rebuilt = new PageImpl<>(
    page.getContent(),
    page.getPageable(),
    page.getContent().size()
);
```

The current element count is not the dataset total. `PageImpl` has some adjustments for totals to reduce inconsistencies on the last page, yet it does not run a query to discover the true total.

Similarly, `new PageImpl<>(page.getContent())` represents a page built from the entire passed-in list, losing the original pagination context.

If you only need to transform each element without changing the result set, `page.map(...)` is the direct expression.

## 10. Dynamic projections can be combined with Page

A query can let the caller pick the element type at call time:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface DynamicTicketRepository
        extends Repository<SupportTicket, Long> {

    <T> Page<T> findByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable,
        Class<T> projectionType
    );
}
```

The caller can select a DTO or an interface:

```java
Page<TicketRow> rows = repository.findByTenantIdAndStatus(
    "ACME",
    "OPEN",
    request,
    TicketRow.class
);

Page<TicketView> views = repository.findByTenantIdAndStatus(
    "ACME",
    "OPEN",
    request,
    TicketView.class
);
```

Each call is a separate query execution; the two variables are not two automatic views of the same fetched page.

The `T` parameter links the returned element type to `Class<T>`. It does not turn any arbitrary class into a valid projection. The target type must still have compatible accessors or constructor.

Rules for recognizing the `Class<T>` parameter for dynamic projections are described in [Spring Data Commons: Dynamic Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projection.dynamic).

When recognized by the infrastructure as a projection-selection parameter, `Class<T>` is not implicitly an ordinary value bound into the query. Tenant filter, status, and pagination parameters must still be passed according to the contract.

For public use cases, a service can choose a fixed return type so callers do not need to know internal projection types.

## 11. Services control page size and ordering

Example service returning a DTO page for a ticket screen:

```java
import java.util.Objects;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TicketSearchService {

    private static final int MAX_PAGE_SIZE = 100;

    private final TicketReadRepository repository;

    public TicketSearchService(TicketReadRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Page<TicketRow> searchOpenTickets(
        String tenantId,
        int pageNumber,
        int pageSize
    ) {
        Objects.requireNonNull(tenantId, "tenantId");

        if (pageNumber < 0) {
            throw new IllegalArgumentException(
                "pageNumber must not be negative"
            );
        }

        if (pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                "pageSize must be between 1 and 100"
            );
        }

        PageRequest request = PageRequest.of(
            pageNumber,
            pageSize,
            Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")
            )
        );

        return repository.findPageByTenantIdAndStatus(
            tenantId,
            "OPEN",
            request
        );
    }
}
```

The example assumes the service is a bean invoked through configured transaction infrastructure and the JPA repository uses a matching transaction manager.

The limit of 100 is an illustrative service policy, not a constant to apply blindly to every system. The DTO here contains only read values, without retaining collections or entity relationships for later access.

A read transaction does not automatically guarantee that the content query and count query see the exact same snapshot across every store configuration and isolation level. Evaluate the consistency level required by the use case when data is changing concurrently.

Page size also limits only the number of root elements. A projection with large nested collection branches can still fetch far more related data than the root row count suggests.

## 12. When only "load more" is needed, use Slice per its contract

If the UI only has a "load more" button, a `Slice<TicketRow>` may be enough:

```java
Slice<TicketRow> slice =
    repository.findSliceByTenantIdAndStatus(
        "ACME",
        "OPEN",
        request
    );

render(slice.getContent());

if (slice.hasNext()) {
    Pageable nextRequest = slice.nextPageable();
    // Use nextRequest for the next fetch.
}
```

`render` is an application display operation. The snippet does not imply a function of that name exists in Spring Data.

Check `hasNext()` before using `nextPageable()`, per the [Slice API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Slice.html) contract. Do not treat a `nextPageable` at the end of a dataset as if it definitely requests a valid next page with data.

Some implementations fetch one extra element to detect whether more data exists, yet you should not assume that is the mandatory strategy of every module.

If using only `List<P>` with `Pageable`, a list whose size equals the page size does not reveal whether more elements follow. Callers should not assert the presence or absence of a next page from that case alone.

If the goal is scanning a very large dataset or paging deeply across many positions, consider store-supported scrolling. Switching projections does not eliminate the cost of deep offsets.

## 13. In-memory Page example to observe metadata

You can construct a sample page for the last page of 53 tickets without a store:

```java
import java.time.Instant;
import java.util.List;
import java.util.stream.LongStream;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;

List<TicketRow> content = LongStream.rangeClosed(41, 53)
    .mapToObj(id -> new TicketRow(
        id,
        "Ticket " + id,
        Instant.parse("2026-01-10T09:00:00Z")
    ))
    .toList();

Page<TicketRow> sample = new PageImpl<>(
    content,
    PageRequest.of(2, 20),
    53
);

Page<TicketCard> cards = sample.map(row ->
    new TicketCard(row.id(), row.title())
);

System.out.println(cards.getNumber());           // 2
System.out.println(cards.getSize());             // 20
System.out.println(cards.getNumberOfElements()); // 13
System.out.println(cards.getTotalElements());    // 53
System.out.println(cards.getTotalPages());       // 3
System.out.println(cards.hasNext());             // false
```

The example uses the declared `TicketRow` and `TicketCard` with corresponding imports. The total value 53 is provided from the assumed dataset, not inferred from the 13-element list.

It illustrates container behavior and element transformation. It does not verify query selection, count queries, DTO mapping, or the performance of a real store.

## 14. Practice: picking the right result contract

With 53 tickets matching the tenant and status filters and a page size of 20, analyze:

| Scenario | What to identify |
| --- | --- |
| Receiving unbounded `List<TicketRow>` | May have loaded the entire result set. |
| Receiving a list via query with `Pageable` | Has data for that range, without total or separate next flag. |
| Receiving the first page | Distinguish the 20 current elements from the total of 53. |
| Receiving page 2 | Contains 13 elements, still with page size 20. |
| Receiving out-of-range page 3 | Empty content does not mean total must be 0. |
| Converting DTO page to response page | Use one-to-one mapping, preserving metadata. |
| Filtering out 17 rows after fetching a page | You no longer have a valid page for the new criteria. |
| Join query produces multiple rows per ticket | Redefine the content unit and the count unit. |
| Using `Set` to drop equal elements | Do not treat it as a fix for pagination or counts. |

When practicing with a real store module, inspect the content query, total calculation, and projection data across the first page, last page, empty set, and out-of-range page.

A complete projection result must align all three parts: the data type of each element, the range of elements fetched, and the metadata describing the result set. Choosing a collection or page according to those three parts helps callers use data cleanly and avoid inferring information the container does not provide.
