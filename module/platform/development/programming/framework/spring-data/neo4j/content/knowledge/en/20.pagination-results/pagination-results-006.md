# Slice and detecting whether more results follow

When an API needs to return chunks of results and only needs to know **whether more data is available to load**, Spring Data's `Slice<T>` is the right choice. With Spring Data Neo4j (SDN), the repository accepts a `Pageable` to specify chunk position and size; the resulting `Slice` provides `hasNext()` without needing to know the total number of matching nodes.

The key difference is that `Slice` does not compute total elements or total pages like `Page<T>`. SDN fetches one extra result beyond the page size to detect whether more data follows. This mechanism fits infinite scroll lists, activity feeds, order lists, or screens displaying only a "Load more" button.

## 1. What problem does `Slice` solve?

Suppose an admin screen needs to display active users in batches of 20. The UI needs to know:

- Which users are in the current batch?
- Should it show a "Next" or "Load more" button?
- If so, where does the next page start?

The screen does not necessarily need to know the exact total number of active users across the entire system. Using `Page<T>` may force Spring Data to run an additional count query to compute total elements and total pages. With `Slice<T>`, the application only needs to know whether at least one result exists after the current batch.

`Slice` holds the data for one batch along with navigation metadata such as page number, size, actual element count, and whether a next page exists.

## 2. Distinguishing `Slice`, `Page`, and `List`

| Return type | Data fetched | Additional info | Suitable when |
| --- | --- | --- | --- |
| `List<T>` with `Pageable` | Only the requested range | Result list without `hasNext()` | Only a batch of data is needed and navigation is managed manually |
| `Slice<T>` | Up to `pageSize + 1` results to detect the next chunk | `hasNext()`, `isLast()`, slice element count, and page info | You only need to know whether more data exists |
| `Page<T>` | Requested page size | Total elements, total pages, and page metadata | UI needs to display "page 2 of 18" or total result count |

For example, with `pageSize = 20`:

- `List<Person>` fetches at most 20 results. The application cannot tell from the `List` alone whether more results follow.
- `Slice<Person>` reads up to 21 results. If a 21st result exists, SDN returns the first 20 elements and marks `hasNext() = true`.
- `Page<Person>` returns page data and may run an additional count query to compute total results.

Fetching one extra element is enough to determine whether a next page exists without counting all matching results. If only 13 results exist when the page size is 20, the slice contains 13 elements and `hasNext()` is `false`.

## 3. Declaring a repository returning `Slice`

Suppose the domain has a `Person` node with an account status:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;

    private String status;
}
```

The repository simply declares `Slice<Person>` and accepts a `Pageable`:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Slice<Person> findByStatus(String status, Pageable pageable);
}
```

This is a derived query. SDN generates Cypher from the method name, the `status` property, and the pagination metadata in `Pageable`. The application does not need to write `SKIP` or `LIMIT` manually for this derived query method.

## 4. Fetching the first page and checking `hasNext()`

`PageRequest` creates a `Pageable` with zero-based page numbering. For example, the first page has index 0 and size 20:

```java
import java.util.List;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.domain.Slice;

Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Order.asc("name"), Sort.Order.asc("personId"))
);

Slice<Person> slice = personRepository.findByStatus("ACTIVE", pageable);

List<Person> people = slice.getContent();
boolean hasMore = slice.hasNext();
```

In this example, results are sorted by name ascending, then by `personId`. The ID field serves as a secondary criterion so the ordering stays deterministic when multiple people share the same name.

`hasNext()` returns `true` if SDN detects at least one result after the current slice. You can use `isLast()` to check whether the current slice is the last one; these two expressions complement each other.

## 5. Loading the next slice

When `hasNext()` is `true`, call `nextPageable()` to create the request for the next batch:

```java
if (slice.hasNext()) {
    Pageable nextPageable = slice.nextPageable();

    Slice<Person> nextSlice = personRepository.findByStatus(
        "ACTIVE",
        nextPageable
    );

    List<Person> nextPeople = nextSlice.getContent();
}
```

`nextPageable()` should only be called when `hasNext()` is `true`. If no more data remains, there is no next page to load.

A service can wrap the response for an API:

```java
import java.util.List;

public record PersonSliceResponse(
    List<Person> items,
    boolean hasNext,
    int page,
    int size
) {}
```

```java
import java.util.List;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;

public PersonSliceResponse findActivePeople(int page, int size) {
    Pageable pageable = PageRequest.of(
        page,
        size,
        Sort.by("name").ascending().and(Sort.by("personId").ascending())
    );

    Slice<Person> slice = personRepository.findByStatus("ACTIVE", pageable);

    return new PersonSliceResponse(
        slice.getContent(),
        slice.hasNext(),
        slice.getNumber(),
        slice.getSize()
    );
}
```

Clients can rely on `hasNext` to render a "Load more" button. If `hasNext` is `false`, the UI can stop paginating without knowing the total result count.

## 6. Commonly used methods on `Slice`

| Method | Meaning |
| --- | --- |
| `getContent()` | List of elements in the current slice |
| `getNumber()` | Zero-based index of the current slice |
| `getSize()` | Requested slice size |
| `getNumberOfElements()` | Actual number of elements in the slice |
| `hasNext()` | Whether a next slice exists |
| `isLast()` | Whether the current slice is the last slice |
| `hasPrevious()` | Whether a previous slice exists |
| `nextPageable()` | Pagination information for the next slice |
| `previousPageable()` | Pagination information for the previous slice |
| `getSort()` | Sorting information of the slice |

`Slice` does not have `getTotalElements()` or `getTotalPages()` like `Page`, because it does not track total elements or total pages. If the UI needs those numbers, consider `Page<T>` and accept the corresponding count query cost.

## 7. Using `Slice` with custom Cypher in `@Query`

For derived queries, SDN generates the paginated query automatically. For custom queries, the Cypher statement must express position and limit using the two special parameters `$skip` and `$limit`.

For example, finding people who have orders in a given status:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)-[:PLACED]->(o:Order)
        WHERE o.status = $orderStatus
        WITH DISTINCT p
        RETURN p
        ORDER BY p.name ASC, p.personId ASC
        SKIP $skip LIMIT $limit
        """)
    Slice<Person> findPeopleByOrderStatus(
        @Param("orderStatus") String orderStatus,
        Pageable pageable
    );
}
```

In this custom query:

- `$skip` receives the offset computed from `Pageable`.
- `$limit` receives the result limit needed by `Slice` to detect whether more data follows.
- `ORDER BY` is declared directly in Cypher.
- `WITH DISTINCT p` eliminates duplicate person rows before applying ordering and pagination, because one person can have multiple orders with the same status.

When using this kind of custom query, pass an unsorted `Pageable`, because SDN does not apply sorting from `Pageable` to a custom Cypher query. For example:

```java
Pageable pageable = PageRequest.of(0, 20, Sort.unsorted());
Slice<Person> slice = repository.findPeopleByOrderStatus("PAID", pageable);
```

Declare a deterministic order in Cypher yourself, ideally with a unique key as a secondary criterion. Omitting `ORDER BY` allows nodes to appear in different orders across calls, making pagination prone to duplicate or skipped elements.

A custom query returning `Slice` does not need a `countQuery`, because a slice only needs to determine whether more data follows. For custom queries returning `Page`, provide an appropriate `countQuery` to compute the total result count. SDN documentation also requires custom Cypher for `Slice` to include both `$skip` and `$limit`; if either is missing, SDN logs a warning and results may not behave as expected.

## 8. Why is deterministic sorting critical?

Offset-based pagination divides a result set into chunks. If the order is non-deterministic, the same node can shift positions across queries.

For example, sorting only by `name` may be insufficient if multiple people share the same name. Add an ID as a secondary criterion:

```cypher
MATCH (p:Person)
WHERE p.status = $status
RETURN p
ORDER BY p.name ASC, p.personId ASC
SKIP $skip LIMIT $limit
```

This ordering creates a consistent sequence because `personId` distinguishes nodes with the same name. For derived queries, pass `Sort` inside `Pageable` using the same principle.

## 9. Watch out when queries traverse relationships

A graph query can produce multiple rows for the same root node. For example, a person with multiple matching orders appears multiple times after `MATCH`:

```cypher
MATCH (p:Person)-[:PLACED]->(o:Order)
WHERE o.status = $status
RETURN p
```

If you paginate directly over these rows, the same person can occupy multiple slots in the slice. That results in fewer unique people in a slice than the requested size and can make results look duplicated.

When the goal is to paginate by `Person` nodes, deduplicate before `ORDER BY`, `SKIP`, and `LIMIT`:

```cypher
MATCH (p:Person)-[:PLACED]->(o:Order)
WHERE o.status = $status
WITH DISTINCT p
RETURN p
ORDER BY p.name ASC, p.personId ASC
SKIP $skip LIMIT $limit
```

The order of clauses matters: `DISTINCT` must happen before slicing pages so each root node occupies only one slot. If you also need aggregated info from relationships, compute or `collect` data per root node before applying pagination.

## 10. Large offsets and data changing between loads

`Pageable` typically uses offsets. The first page has offset 0; subsequent pages have offsets equal to the number of elements already passed. For very deep pages, the database still must traverse or skip a large number of results before returning the needed slice. Thus, offset pagination can become inefficient as offsets grow large.

Additionally, if data is inserted or deleted between two loads, offset positions can shift. A node from a previous page can reappear, or another node can be skipped. Deterministic ordering mitigates issues from duplicate sort values, but it does not create a snapshot across independent requests.

For very large or continuously updated lists, consider cursor/keyset pagination based on the last read values, such as the `(name, personId)` pair. The next query then filters for nodes after the last key instead of skipping a large offset. This is a separate query strategy; `Slice` with `PageRequest` remains offset-based by default.

## 11. Choosing `Slice` or `Page` in an API?

| UI requirement | Choice |
| --- | --- |
| Only a "Load more" button | `Slice<T>` |
| Infinite scroll, only need to know if more data exists | `Slice<T>` |
| Show "viewing 20 results" without needing total | `Slice<T>` |
| Show "page 2 / 12" | `Page<T>` |
| Need total result count to display a counter | `Page<T>` or a separate count query |
| Only fetch a batch of data without automatic navigation | `List<T>` with `Pageable` |

Do not use `Page<T>` simply because the UI has a next button. If only `hasNext()` is needed, `Slice<T>` avoids requesting the total result count and can save a significant count query on large graphs.

## 12. `Slice` verification checklist

Before exposing pagination in an API, verify:

1. The repository method returns `Slice<T>` and accepts a non-null `Pageable`.
2. `PageRequest` uses zero-based page indices and a reasonable size.
3. Derived queries have deterministic sorting; custom queries declare `ORDER BY` explicitly.
4. Custom `@Query` includes both `$skip` and `$limit`.
5. Custom queries pass an unsorted `Pageable` if ordering is written directly in Cypher.
6. If the query traverses multiple relationships, duplicate root-node rows are eliminated before paginating.
7. Code calls `nextPageable()` only when `hasNext()` is `true`.
8. Integration tests cover first page, middle page, last page, empty set, and duplicates caused by relationships.
9. For deep offsets, measure performance and consider cursor/keyset pagination.

## Conclusion

`Slice<T>` is the right abstraction when an application only needs to know whether more results follow. SDN fetches up to `pageSize + 1` results to determine `hasNext()` without requiring a count query like `Page<T>`. For derived queries, simply pass `Pageable`; for custom Cypher, include both `$skip` and `$limit`, declare a deterministic order, and pass an unsorted `Pageable` if sorting is specified in the query. When queries traverse relationships, deduplicate root nodes before paginating. For deep offsets or continuously changing data, consider cursor/keyset pagination.

## References

- [Spring Data Neo4j 8.2.0 — Paging, Iterating Large Results, Sorting & Limiting](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j 7.0.2 — Custom queries returning Page or Slice](https://docs.spring.io/spring-data/neo4j/docs/7.0.2/reference/html/)
