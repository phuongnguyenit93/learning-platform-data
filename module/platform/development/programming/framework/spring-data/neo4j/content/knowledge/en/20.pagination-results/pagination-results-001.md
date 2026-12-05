# Choosing a single entity, `Optional`, `List`, `Page`, `Slice`, or `Stream` as supported

The return type of a repository method expresses how many results the application expects and what information it needs about that result set. In Spring Data Neo4j (SDN), you can return a single entity when the query guarantees at most one result, use `Optional` when the result may not exist, use `List` for a bounded result set, or choose `Page`, `Slice`, and `Stream` when handling large datasets appropriately.

Choosing the right return type makes the repository contract clearly reflect business semantics and avoids loading excessive data into memory. For `Page` and `Slice`, SDN requires a `Pageable` parameter to know the page position, size, and ordering. For `Stream`, the application must manage the lifecycle of resources opened while reading results.

## 1. Start from the expected number of results

Before choosing a return type, answer three questions:

1. Can the query return zero results, exactly one result, or multiple results?
2. Does the caller need all results, a subset of results, or only sequential iteration?
3. Does the caller need the total result count and total page count, or only whether more data is available?

| Return type | Number of results | Additional metadata | Suitable use case |
|---|---|---|---|
| `Article` | At most one | None | Query is guaranteed to return one entity or accepts `null` when absent |
| `Optional<Article>` | Zero or one | Explicitly represents absence | Lookup by unique code, slug, or ID |
| `List<Article>` | Zero to many | None | Small or bounded result set that needs full processing |
| `List<Article>` with `Pageable` | Only a slice of results | No total page count | Need to limit returned data without needing the total count |
| `Page<Article>` | One page | Total elements and total pages | UI needs to display page numbers or total result count |
| `Slice<Article>` | One slice of data | Whether a next slice exists | Sequential browsing without counting the entire dataset |
| `Stream<Article>` | Incremental iteration | No pagination metadata | Processing many results sequentially while avoiding holding the whole list in memory |

`Page`, `Slice`, and `Stream` are distinct options. `Page` additionally returns total counts; `Slice` returns whether a next page exists; `Stream` provides a way to iterate through results and can keep query resources open during consumption.

## 2. Single entity and `Optional<T>`

If a query must return at most one entity, you can declare the entity type directly:

```java
Article findBySlug(String slug);
```

If no result is found, an entity-typed method can return `null`. If the query returns more than one result, Spring Data throws `IncorrectResultSizeDataAccessException`. Therefore, only use a single-entity return type when query conditions and data constraints guarantee uniqueness.

In most lookup cases where data may not be found, `Optional<T>` expresses the intent more clearly:

```java
Optional<Article> findBySlug(String slug);
```

The caller must handle both states:

```java
Article article = articleRepository.findBySlug(slug)
    .orElseThrow(() -> new ArticleNotFoundException(slug));
```

`Optional` represents zero or one result. If the query returns multiple results, it does not arbitrarily pick one; Spring Data throws a result-size error. If business logic genuinely wants the first record in a deterministic order, use a limiting keyword such as `findFirstBy...OrderBy...` and declare an explicit order.

Do not use `Optional<List<Article>>` for normal queries. A collection with no results is already naturally represented by an empty list; `Optional` is meant for a single result that may be absent.

## 3. `List<T>` when all results are needed

`List<T>` is suitable when the result set is small or the application truly needs to process all results:

```java
List<Article> findByStatus(String status);
```

If there are no results, the repository returns an empty list instead of `null`. For an unbounded query, SDN must fetch all results to construct the collection. If the query matches hundreds of thousands of nodes, keeping all entities in memory can increase processing time and heap usage.

`List<T>` can also be combined with `Pageable`:

```java
List<Article> findByCategory(String category, Pageable pageable);
```

In this case, SDN only fetches the segment of results defined by `Pageable`. The caller receives a plain list without total element or page metadata. This is suitable when the UI only needs the list for a current page and does not need to display the total page count.

If you only need sorting without pagination, use `Sort`:

```java
List<Article> findByStatus(String status, Sort sort);
```

Do not pass both `Pageable` and `Sort` to the same query method because `Pageable` already carries sorting information.

## 4. Pagination with `Page<T>`

`Page<T>` represents a page of data and provides total elements, total pages, current page number, and navigation flags. A method returning `Page` must accept a `Pageable`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Article> findByStatus(String status, Pageable pageable);
```

Create a page request in the service layer:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("publishedAt"),
        Sort.Order.asc("id")
    )
);

Page<Article> page = articleRepository.findByStatus("PUBLISHED", pageable);
```

Page indices start at `0`. The example above retrieves the first 20 results, sorted by publication timestamp descending and using `id` as a secondary criterion to keep the order deterministic when multiple articles share the same timestamp.

`Page` needs to know the total number of results. Therefore, SDN must run an additional count query alongside the query that fetches page content. For derived queries, the framework can infer the count query from the search criteria. A count query can be expensive on a large graph, especially when criteria traverse multiple relationships.

### Count queries with custom Cypher

When using `@Query`, you need to design both the data-fetching query and the count query. The example below illustrates how to write this using SDN 7.x's custom query pagination mechanism: the main query has `$skip` and `$limit`, while `countQuery` returns the total number of matching results.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query(
    value = """
        MATCH (a:Article)
        WHERE a.status = $status
        RETURN a
        ORDER BY a.publishedAt DESC, a.id ASC
        SKIP $skip LIMIT $limit
        """,
    countQuery = """
        MATCH (a:Article)
        WHERE a.status = $status
        RETURN count(a)
        """
)
Page<Article> findPageByStatus(
    @Param("status") String status,
    Pageable pageable
);
```

In custom queries, `$skip` and `$limit` receive the offset and page size from `Pageable`. The count query must use the same filter conditions as the main query, without `ORDER BY`, `SKIP`, or `LIMIT`. The example sets the ordering directly in Cypher, so pass an unsorted `Pageable`; if dynamic sorting is needed, use the mechanism supported by your SDN version for custom queries. Check the documentation for your project's exact SDN version because handling `Pageable` in custom Cypher may have specific requirements for placeholders and sorting.

If the query traverses multiple relationships and can produce multiple records for the same root node, deduplicate the main query with `RETURN DISTINCT a` and count with `count(DISTINCT a)`. Otherwise, the number of elements on the page and the total element count may be miscounted.

## 5. Using `Slice<T>` when the total count is not needed

`Slice<T>` provides a chunk of data along with whether a next chunk exists. It does not require the total element count across the entire query, so it typically avoids a count query:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Slice<Article> findByFeaturedTrue(Pageable pageable);
```

The caller can navigate as follows:

```java
Slice<Article> slice = articleRepository.findByFeaturedTrue(
    PageRequest.of(0, 20)
);

if (slice.hasNext()) {
    Slice<Article> nextSlice = articleRepository.findByFeaturedTrue(
        slice.nextPageable()
    );
}
```

SDN typically fetches one extra result beyond the requested size to determine whether more data exists. If 20 elements are requested, the system may read 21 elements, return the first 20, and set `hasNext` accordingly.

`Slice` fits a "Load more" button, infinite-scroll lists, or batch-by-batch traversal tasks. If the UI needs "Page 3 of 12" or a total record count, `Slice` does not provide that information; use `Page` or a separate count query when genuinely needed.

### Custom Cypher returning `Slice`

For derived queries, SDN handles `Pageable` for you. For a custom `@Query`, the query must have deterministic ordering and the pagination placeholders required by your SDN version:

```java
@Query("""
    MATCH (a:Article)
    WHERE a.featured = true
    RETURN a
    ORDER BY a.publishedAt DESC, a.id ASC
    SKIP $skip LIMIT $limit
    """)
Slice<Article> findFeaturedSlice(Pageable pageable);
```

A custom query returning `Slice` does not need a count query. When the query already specifies `ORDER BY`, clarify how sorting from `Pageable` is handled; the example above uses fixed ordering in Cypher. Do not assume every SDN version automatically injects dynamic sorting into a custom query.

## 6. Iterating results with `Stream<T>`

`Stream<T>` allows incremental result processing instead of requiring a `List` holding all data:

```java
import java.util.stream.Stream;

Stream<Article> streamByStatus(String status);
```

A stream can hold driver cursors or query resources open while the application consumes data. Therefore, you must close the stream after use. The safe way is using try-with-resources:

```java
try (Stream<Article> articles =
         articleRepository.streamByStatus("PUBLISHED")) {
    articles.forEach(article -> exportArticle(article));
}
```

For long-running tasks, keep the stream within the scope of the transaction and the operation consuming it. Do not return a stream out of a service and let another layer consume it after the transaction or query resources have closed.

Example of keeping stream consumption within a transactional service method:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public void exportPublishedArticles() {
    try (Stream<Article> articles = articleRepository.streamByStatus("PUBLISHED")) {
        articles.forEach(this::exportArticle);
    }
}
```

`Stream` is an imperative Java API, not equivalent to reactive `Flux`. If the application uses reactive repositories, use the reactive types supported by SDN and separately verify pagination capabilities in the version being used.

Note on reactive support: SDN 7.0.x documentation explicitly states that paging mechanisms are not available in the reactive repository API in that version. Therefore, do not assume you can substitute `Page` or `Slice` with the same return types in a reactive repository; check your release's documentation and design a `Flux` flow or Cypher limits accordingly.

## 7. Choosing return types for a repository

Combined example of return types for the `Article` entity:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ArticleRepository extends Neo4jRepository<Article, Long> {

    Optional<Article> findBySlug(String slug);

    List<Article> findByStatus(String status);

    Page<Article> findByStatus(String status, Pageable pageable);

    Slice<Article> findByFeaturedTrue(Pageable pageable);

    List<Article> findByCategory(String category, Pageable pageable);

    Stream<Article> streamByStatus(String status);
}
```

Methods sharing the name `findByStatus` remain valid because one method lacks `Pageable` while the other has `Pageable`; the return type does not distinguish overloads in Java. Property names in derived queries must match the domain entity.

## 8. Deterministic sorting and limits of offset pagination

Pagination with `Pageable` usually uses offset and limit. With large offsets, Neo4j still has to traverse or skip many results before returning the requested page. Deeper pages can become increasingly expensive.

Several principles help keep pagination reliable:

- Always set an explicit order when paginating. If multiple nodes share the same sort value, add a unique property as a secondary criterion.
- Use appropriate indexes for frequently filtered and sorted properties; verify with `EXPLAIN` or `PROFILE`.
- Cap page size at the API layer so clients cannot request an excessively large page.
- Avoid `Page` if the UI does not use the total element count; `Slice` or `List` with `Pageable` can save a count query.
- For very large datasets and deep traversal, consider keyset/scrolling or anchor-based queries instead of large offsets, if supported by your project's version and API.

Deterministic ordering is especially important when data is added or updated while users flip pages. If you only sort by `publishedAt` and multiple articles share the same timestamp, a record can appear on two pages or be skipped when ordering shifts between queries.

## 9. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning a single entity for a query that can have multiple results | Throws `IncorrectResultSizeDataAccessException` | Use `List`, `Page`, `Slice`, or limit with `First`/`Top` |
| Using a single entity without handling the absent case | Receives `null` and can cause errors in the caller | Use `Optional<T>` when the result may be absent |
| Using `List` for a very large graph | Consumes excessive memory and materialization time | Use `Page`, `Slice`, or `Stream` as needed |
| Using `Page` even when total count is not needed | Triggers an unnecessary count query | Use `Slice` or `List` combined with `Pageable` |
| Custom `Page` without a proper count query | Incorrect total element or page count | Write `countQuery` with the same filter conditions as the main query |
| Custom query missing `$skip`/`$limit` per SDN contract | `Pageable` does not limit results as expected | Check your SDN version's custom query guide and declare required placeholders |
| Using `Stream` without closing it | Leaks query or connection resources | Use try-with-resources |
| Paginating without a unique ordering | Results across pages may duplicate or be missed | Add a unique secondary sort criterion |
| Using overly large offsets | Slow queries when navigating to deep pages | Consider keyset/scrolling or cursor-based pagination |

## 10. Process for choosing a return type

1. If the query guarantees at most one result and the data always exists, you can return a single entity.
2. If a single result may not exist, prefer `Optional<T>`.
3. If all results of a small result set are needed, use `List<T>`.
4. If a segment of results is needed without the total count, use `Slice<T>` or `List<T>` with `Pageable`.
5. If total elements and total pages are needed, use `Page<T>` and verify an appropriate count query.
6. If many results need sequential processing, use `Stream<T>` and close the stream properly.
7. For custom Cypher, verify `skip`, `limit`, `countQuery`, and sorting requirements for your project's SDN version.

## 11. Self-check

1. If a query may not find an entity, why is `Optional<T>` clearer than a single entity type?
2. What happens if a method returns `Optional<Article>` but the Cypher query produces multiple results?
3. What is the most important difference between `Page<T>` and `Slice<T>`?
4. Why does `Page<T>` usually require an additional count query?
5. When is `List<T>` combined with `Pageable` sufficient?
6. Why must `Stream<T>` be closed with try-with-resources?
7. Why is a unique secondary sort criterion needed when paginating?

Choose the return type based on how the caller consumes results: a single entity, a potentially absent result, an entire list, a page with total counts, a slice with a next-page indicator, or a sequentially consumed stream. With SDN, pay special attention to `Page` count queries, pagination placeholders in custom Cypher, and `Stream` resource lifecycles.
