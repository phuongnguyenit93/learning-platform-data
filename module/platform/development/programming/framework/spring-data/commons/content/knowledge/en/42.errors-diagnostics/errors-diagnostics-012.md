# Page, count, Sort, or ScrollPosition returning unexpected data

## 1. Separate data bugs, metadata bugs, and resume-position bugs

In the **Errors and diagnostics** chapter of the **SPRING_DATA_COMMONS** module, "pagination returns wrong results" can refer to several distinct problems:

- Right records, wrong order.
- Right page content, wrong total.
- First page skipped due to index confusion.
- One record appearing on two pages.
- Scrolling dropping the first element.
- Cursor failing to resume properly when filters or sorts change.

These symptoms must be checked at different layers: input request, content query, count query, ordering, and scrolling state.

One way to analyze it:

~~~text
Filter + page/size or ScrollPosition + Sort
                       |
                       v
             Actual store query
                       |
                       v
        Content + metadata or Window
                       |
                       v
          Mapper / API / consuming UI
~~~

Do not start by adding or subtracting one across multiple layers at once. First record the values at each boundary.

This lesson uses **Java 17 and Spring Data JPA/Commons 3.5** for illustration. Querying, counting, and scrolling capabilities must be cross-checked when using another store or version.

## 2. Read `Page` metadata accurately

| Property | Meaning |
| --- | --- |
| `getNumber()` | Current page index |
| `getSize()` | Requested page size |
| `getNumberOfElements()` | Actual number of elements on the current page |
| `getTotalElements()` | Total elements in the matching result set |
| `getTotalPages()` | Total pages per available metadata |
| `hasNext()` | Whether a next page exists per metadata |

Example with 7 matching results, page size 3:

| Page number | Expected content | Number of elements | Total elements | Total pages |
| --- | --- | --- | --- | --- |
| 0 | First 3 elements | 3 | 7 | 3 |
| 1 | Next 3 elements | 3 | 7 | 3 |
| 2 | Last 1 element | 1 | 7 | 3 |

On the last page, `size` can still be 3 while `numberOfElements` is 1. This is not a bug.

An out-of-range page can be empty even when `total` is greater than 0. Do not use `isLast()` alone to conclude that the requested index is the index of the last valid page.

`Page` carries total metadata; `Slice` focuses on a chunk of results plus continuation capability; `Window` provides positions for continued scrolling. Do not swap these types while keeping all expectations about totals unchanged.

## 3. Small reproduction model with deterministic ordering

The following public types live in separate Java files under package `example.feed`. The application already has appropriate JPA configuration, repositories, and a test database.

### 3.1. Illustrative entity

~~~java
package example.feed;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "feed_item")
public class FeedItem {

    @Id
    private Long id;

    @Column(name = "tenant_key", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String status;

    private String title;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected FeedItem() {
    }

    public FeedItem(
            Long id,
            String tenantId,
            String status,
            String title,
            Instant createdAt) {

        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
        this.title = title;
        this.createdAt = createdAt;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
~~~

IDs are assigned directly by the fixture for easy comparison. Another application may use a different ID strategy; the requirement is having a stable tie-breaker key.

### 3.2. Repository

~~~java
package example.feed;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface FeedRepository
        extends JpaRepository<FeedItem, Long> {

    Page<FeedItem> findByTenantIdAndStatus(
            String tenantId,
            String status,
            Pageable pageable);

    @Query(
            value = """
                    select f
                      from FeedItem f
                     where f.tenantId = :tenantId
                       and f.status = :status
                    """,
            countQuery = """
                    select count(f)
                      from FeedItem f
                     where f.tenantId = :tenantId
                       and f.status = :status
                    """)
    Page<FeedItem> search(
            @Param("tenantId") String tenantId,
            @Param("status") String status,
            Pageable pageable);

    Window<FeedItem>
    findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
            String tenantId,
            String status,
            ScrollPosition position);
}
~~~

The `Page` methods can accept dynamic sorting via `Pageable`. The `Window` method uses query derivation, a cap of three elements, and fixed ordering.

Do not attach a string-based `@Query` to a `Window` method and assume all scrolling features remain supported. Module-specific limitations are covered in Section 9.

## 4. Page index and offset: pinpoint where conversion happens

### 4.1. `PageRequest` is 0-indexed

~~~java
PageRequest.of(0, 20); // First page
PageRequest.of(1, 20); // Second page
~~~

For a standard `PageRequest`:

~~~text
offset = pageNumber × pageSize
~~~

`PageRequest.of(1, 20)` does not mean starting at element 1. It requests page index 1, which corresponds to skipping 20 elements of the filtered and sorted set.

The page number must be non-negative and the page size must be greater than 0. See [PageRequest in Commons 3.5](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/domain/PageRequest.java).

### 4.2. A 1-based UI must convert only once

If a public API intentionally accepts 1 as the first page, convert to the 0-based internal index at one clear boundary.

Example helper accepting a UI page number:

~~~java
package example.feed;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

public final class FeedPaging {

    private FeedPaging() {
    }

    public static Pageable fromUi(
            int uiPage,
            int size,
            String sortKey,
            Sort.Direction direction) {

        if (uiPage < 1 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Invalid page or size");
        }

        String property = switch (sortKey) {
            case "created" -> "createdAt";
            case "title" -> "title";
            default -> throw new IllegalArgumentException(
                    "Unsupported sort key");
        };

        Sort sort = Sort.by(direction, property)
                .and(Sort.by(direction, "id"));

        return PageRequest.of(uiPage - 1, size, sort);
    }
}
~~~

This helper is for unconverted 1-based input. If a web argument resolver or another layer already converted to 0-based indexing, do not subtract 1 a second time.

Also check the actual page size after API limits are applied. A request with `size=100` capped to `20` by a resolver can cause callers to misinterpret offsets if they look only at the original request.

### 4.3. Do not mix units

These values are distinct:

- Page number: page index per internal convention.
- Offset: number of elements skipped in the result set.
- Scrolling position: boundary used to resume.
- Index inside a `Window`: local position of an element within that `Window`.

If a client sends `offset=40`, do not pass `40` straight into `pageNumber` expecting to start at element 40.

## 5. Count must count the same logical set as content

### 5.1. Re-check predicates

In the `search` method, both the content query and `countQuery` include `tenantId` and `status`.

A common bug is when the content query filters by tenant, status, and visibility permissions, while the count query only counts all records for the tenant. The content can be right while the total is inflated.

Build a comparison table:

| Component | Content query | Count query |
| --- | --- | --- |
| Tenant | Must match | Must match |
| Status | Must match | Must match |
| Permission/visibility conditions | Must match | Must match |
| Joins altering the root set | Requires analysis | Requires corresponding analysis |
| Grouping or distinct | Defines the result unit | Must count that exact unit |
| Sort | Needed for content order | Usually not a counting condition |

Do not use an unfiltered `repository.count()` as the total for a filtered query unless that is explicitly the desired contract.

### 5.2. Counting roots differs from counting joined rows

If a root object has multiple child records, a join can produce multiple rows per root.

When the screen displays distinct roots, the count must reflect matching roots. Counting joined rows does not automatically equal that root count.

For queries with `DISTINCT` or `GROUP BY`, clarify what "one element" means: an entity, a distinct value, or a group. Do not assume a `countDistinct...` method name always expresses the exact distinct semantics business logic requires.

Complex native queries or special query shapes may require a dedicated `countQuery` or custom implementation. Do not mechanically swap `SELECT ...` with `count(*)`.

### 5.3. `Page` does not always run `COUNT`

Some execution paths infer the total from content and `Pageable` to skip `COUNT` when enough information is already known. Not seeing `COUNT` in logs does not by itself prove metadata is broken.

This optimization can be seen in [PageableExecutionUtils](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/support/PageableExecutionUtils.java).

If a joined query, deduplication, or post-query processing alters the element count so it no longer reflects the shape assumed by pagination, analyze both the query and the `Page` construction step. Do not jump to conclusions from a single short page.

### 5.4. Do not discard metadata while mapping

Error-prone approach:

~~~java
new PageImpl<>(
        mappedContent,
        pageable,
        mappedContent.size());
~~~

The size of one page's content is not the total number of matching elements.

For a one-to-one transformation, preserve metadata using:

~~~java
Page<FeedCard> cards = page.map(item ->
        new FeedCard(item.getId(), item.getTitle()));
~~~

The snippet above assumes the application has `record FeedCard(Long id, String title)`.

If you filter out elements in Java after the query finishes, keeping the old total can also be wrong. Conditions determining the result set should be expressed in the query or in a suitable pagination design.

`PageImpl` can also adjust the total based on the content of the last page to reduce inconsistencies; thus the total after wrapping is not always a verbatim copy of the input value. See [PageImpl API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/domain/PageImpl.html).

## 6. `Sort`: right property, right direction, and a tie-breaker key

### 6.1. Java properties differ from column names

The entity has property `createdAt` mapped to column `created_at`. For domain-model queries, sorting typically uses:

~~~java
Sort.by("createdAt");
~~~

Do not switch to `Sort.by("created_at")` just because the database uses that column name.

With custom JPQL, sorting can also reference valid query aliases. The rules are not the same as passing an arbitrary SQL expression as a property name.

### 6.2. `Sort` must be attached to the `Pageable` actually used

Configuration objects typically return a new instance when modified.

~~~java
Sort sort = Sort.by("createdAt").ascending();
sort = sort.and(Sort.by("id").ascending());

Pageable pageable = PageRequest.of(0, 3, sort);
~~~

If you construct a new `Sort` yet still call the repository with an old `Pageable` lacking `Sort`, the query has not received the new configuration.

Similarly, calling a method that returns a new `PageRequest` and discarding its return value leaves the old request unchanged.

### 6.3. Equal keys need a deterministic tie-breaker

If multiple records share the same `createdAt`, sorting only by `createdAt` leaves their relative order unspecified.

An explicit order for the example:

~~~java
Sort.by("createdAt").ascending()
        .and(Sort.by("id").ascending());
~~~

`id` acts as the tie-breaker key. For offset pagination, lacking a sufficiently deterministic order can cause the exact same static data to be paginated inconsistently.

`Sort.unsorted()` does not mean the backend automatically sorts by ID or insertion order.

### 6.4. Check collation, nulls, and expressions

String ordering is affected by collation and store capabilities. Accented characters, letter casing, or digits embedded in strings may not sort the way the UI assumes.

`nullsFirst`, `nullsLast`, and `ignoreCase` must be evaluated per store/query; null handling in `Sort` is a hint, not a guarantee that every backend applies it identically. See [Commons Sort](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/domain/Sort.java).

JPA has property/path validation rules and `JpaSort.unsafe` for certain expression cases. That is not a general fix for wrong property names. See [Using Sort in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.sorting).

## 7. `ScrollPosition` is a continuation boundary, not a page number

### 7.1. Initial position differs from position zero

Two calls have different meanings:

~~~java
ScrollPosition.offset();
ScrollPosition.offset(0);
~~~

- `offset()`: initial position, not yet pointing to a specific element.
- `offset(0)`: position of the element at offset 0.

Scrolling treats the supplied position as **exclusive**: starting after that position. Therefore, using `offset(0)` expecting to start from the first element can skip the very first element.

| Value | Intent in the example |
| --- | --- |
| `ScrollPosition.offset()` | Start from the beginning |
| `ScrollPosition.offset(0)` | Resume after the first element |
| `ScrollPosition.keyset()` | Start keyset scrolling |
| `window.positionAt(window.size() - 1)` | Position of the last element in the current `Window` |

The factory methods are documented in [ScrollPosition API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/domain/ScrollPosition.html).

### 7.2. Obtain the position from the `Window` just read

A loop meaning "process the whole `Window`, then advance":

~~~java
ScrollPosition position = ScrollPosition.offset();

while (true) {
    Window<FeedItem> window = repository
            .findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                    "north",
                    "OPEN",
                    position);

    if (window.isEmpty()) {
        break;
    }

    for (FeedItem item : window) {
        consume(item);
    }

    if (!window.hasNext()) {
        break;
    }

    position = window.positionAt(window.size() - 1);
}
~~~

This snippet assumes `repository` and `consume` exist at the call site. It illustrates advancing the position, not a snapshot guarantee across the whole loop.

Do not take `positionAt(0)` after processing an entire `Window`: the next window would start after the first element, re-reading the remaining elements just processed.

Do not call `positionAt(size - 1)` on an empty `Window`. And do not add page size to a keyset position as if calculating an offset.

`Window` supplies element positions within its own results; the API can fail when the index is invalid or a position cannot be built. See [Commons Window](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/domain/Window.java).

### 7.3. Keyset must include enough keys to pinpoint the boundary

With ascending order on `createdAt` then `id`, the logical boundary after an item with keys `(t, k)` can be interpreted as:

~~~text
createdAt > t
OR
(createdAt = t AND id > k)
~~~

Tenant/status filters must remain outside this boundary group.

Keeping only `t` while dropping `k` can skip records sharing the same timestamp as the last item of the previous `Window`. With descending order, comparison directions must also match; do not blindly assume `>` for every sort.

The framework builds keyset positions from results. Prefer using the position supplied by `Window` rather than hand-building an incomplete key map.

### 7.4. Nulls and projections missing key fields

Keyset filtering requires non-null sort properties under the capabilities described in this Commons/JPA line. A nullable field can prevent continuation conditions from rebuilding as expected.

In the example, `createdAt` is declared non-null and `id` disambiguates rows.

If `Window` returns a projection, it must include the properties used to extract keys, including the tie-breaker key required by scrolling. A DTO with only `title` is not enough for keyset scrolling based on `createdAt` and `id`.

Do not round or alter key types when serializing and restoring a cursor. Use values matching the store's actual data. See [Spring Data Commons Scrolling](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/scrolling.html).

### 7.5. Do not reuse a cursor for a different query

A cursor is meaningful only with matching filters, sort, direction, and data model.

If the caller changes `tenant`, `status`, or sort order, restart from the beginning or enforce a cursor contract that validates original criteria. Do not reuse an old position and treat odd results as a repository bug.

A cursor API should bind the position to the query configuration and its format version. That is an application contract; `ScrollPosition` does not automatically encode every HTTP condition of the application.

## 8. Mutating data can put subsequent reads on different snapshots

### 8.1. Offsets can shift under inserts/deletes

Suppose page one reads `A, B, C`. Before reading page two, a record is inserted before `A` or a record before the boundary is deleted.

The next read's offset is still the same number, yet positions in the result set have shifted. Results may duplicate or skip records compared to the initial list.

Deterministic sorting fixes the order of the data being evaluated; it does not freeze the dataset between requests.

### 8.2. Keyset is not automatically a snapshot

Keyset resumes by key values instead of skipping a row count. However, if a record changes its sort value or filter-matching status mid-traversal, it can still cross the boundary differently than before.

Do not treat a cursor as a database snapshot token merely because it contains a keyset.

For export jobs requiring a consistent result set, establish an explicit policy such as an appropriate snapshot, a locked ID set, or matching business criteria. Each option carries its own cost and limits.

A maximum `createdAt` cutoff can bound new records per chosen rule, yet does not prevent status edits, deletes, or updates to older records.

### 8.3. Content and count can observe different points in time

If the content query and count query are two separate statements, concurrent updates can prevent them from reflecting the same state.

Being inside one transaction does not guarantee every statement sees the exact same snapshot at every isolation level. For example, PostgreSQL `Read Committed` allows consecutive statements to see different committed states. See [PostgreSQL 17 Transaction Isolation](https://www.postgresql.org/docs/17/transaction-iso.html).

Before rewriting queries or forcing totals to match artificially, verify whether data changed between the two observations.

If absolute consistency between content and total is mandatory, design a mechanism appropriate to the backend and actual execution model; do not merely add `readOnly=true` and assume the requirement is satisfied.

## 9. Check capabilities of the active module and query

### 9.1. JPA 3.5

In the illustrated JPA line, the Scroll API supports the forms documented by the module, including query methods, Query by Example, and Querydsl.

The 3.5 documentation notes that scrolling is not yet supported with string-based query methods or stored procedure query methods. Therefore, the `Window` method in the example uses query derivation; `@Query` methods serve `Page` only.

See [Scrolling Large Query Results in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.scrolling).

Having `ScrollPosition` on the classpath via Commons does not mean every query implementation in every module can handle it.

### 9.2. MongoDB

When totals are wrong, distinguish filtered counts from whole-collection estimated counts, and check skip/limit plus the exact filter custom code passes to the count operation.

Spring Data MongoDB distinguishes `countDocuments` and `estimatedCount` by API/configuration. See [Counting Documents](https://docs.spring.io/spring-data/mongodb/reference/4.5/mongodb/template-document-count.html).

Do not use a whole-collection estimate as the exact total of a tenant/status-filtered list if the contract requires the filter-matching count.

### 9.3. JDBC, R2DBC, and other modules

Separately verify `Pageable`, `Sort`, `Window`, and custom query support for the running version. Do not copy a method signature from JPA to another module and assume queries, counts, or cursors share identical semantics and support levels.

For reactive paths, also make sure the pipeline is subscribed and the observed output is not an unexecuted publisher.

## 10. Integration tests reproducing boundaries

### 10.1. Fixture with intentional duplicate timestamps

IDs `1–7` belong to `north`/`OPEN`. Create pairs sharing `createdAt` so the `Window` boundary cuts across a group with identical timestamps.

Add `south`/`OPEN` and `north`/`CLOSED` records to catch missing filters. If you seed only records meant to be returned, a query missing filter conditions can still pass.

### 10.2. Test metadata, initial offset, and keyset

~~~java
package example.feed;

import java.time.Instant;
import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Sort;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest(
        properties = "spring.jpa.hibernate.ddl-auto=create-drop")
class FeedPagingTest {

    @Autowired
    private FeedRepository repository;

    @Autowired
    private TestEntityManager entityManager;

    @BeforeEach
    void seed() {
        Instant base = Instant.parse(
                "2025-01-01T00:00:00Z");

        for (long id = 1; id <= 7; id++) {
            entityManager.persist(new FeedItem(
                    id,
                    "north",
                    "OPEN",
                    "Item " + id,
                    base.plusSeconds((id - 1) / 2)));
        }

        entityManager.persist(new FeedItem(
                8L, "south", "OPEN", "Other tenant", base));

        entityManager.persist(new FeedItem(
                9L, "north", "CLOSED", "Other status", base));

        entityManager.flush();
        entityManager.clear();
    }

    @Test
    void lastPageKeepsRequestedSizeAndFilteredTotal() {
        Sort sort = Sort.by("createdAt").ascending()
                .and(Sort.by("id").ascending());

        var firstPage = repository.search(
                "north",
                "OPEN",
                PageRequest.of(0, 3, sort));

        assertThat(firstPage.getTotalElements()).isEqualTo(7);

        var page = repository.search(
                "north",
                "OPEN",
                PageRequest.of(2, 3, sort));

        assertThat(page.getContent())
                .extracting(FeedItem::getId)
                .containsExactly(7L);

        assertThat(page.getNumber()).isEqualTo(2);
        assertThat(page.getSize()).isEqualTo(3);
        assertThat(page.getNumberOfElements()).isEqualTo(1);
        assertThat(page.getTotalElements()).isEqualTo(7);
        assertThat(page.getTotalPages()).isEqualTo(3);
        assertThat(page.hasNext()).isFalse();
    }

    @Test
    void initialOffsetDiffersFromPositionZero() {
        var initial = repository
                .findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                        "north",
                        "OPEN",
                        ScrollPosition.offset());

        var afterFirst = repository
                .findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                        "north",
                        "OPEN",
                        ScrollPosition.offset(0));

        assertThat(initial.getContent())
                .extracting(FeedItem::getId)
                .containsExactly(1L, 2L, 3L);

        assertThat(afterFirst.getContent())
                .extracting(FeedItem::getId)
                .containsExactly(2L, 3L, 4L);
    }

    @Test
    void keysetKeepsRowsSharingBoundaryTimestamp() {
        var first = repository
                .findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                        "north",
                        "OPEN",
                        ScrollPosition.keyset());

        var second = repository
                .findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                        "north",
                        "OPEN",
                        first.positionAt(first.size() - 1));

        var third = repository
                .findFirst3ByTenantIdAndStatusOrderByCreatedAtAscIdAsc(
                        "north",
                        "OPEN",
                        second.positionAt(second.size() - 1));

        assertThat(Stream.of(first, second, third)
                .flatMap(window ->
                        window.getContent().stream())
                .map(FeedItem::getId)
                .toList())
                .containsExactly(
                        1L, 2L, 3L, 4L, 5L, 6L, 7L);

        assertThat(first.hasNext()).isTrue();
        assertThat(second.hasNext()).isTrue();
        assertThat(third.hasNext()).isFalse();
    }
}
~~~

This example assumes an isolated test database with no seed outside the fixture. Test runs are isolated according to the JPA test configuration.

The first test checks total on a full page and metadata on the last page; checking only the current element count would miss total bugs.

The second test guards the distinction between initial position and `offset(0)`. The third intentionally places identical timestamps on both sides of the boundary, catching a missing tie-breaker key.

These tests use static data. Testing inserts/deletes or changing sort keys mid-traversal requires separate transaction and timing scenarios, not extrapolated from static tests.

## 11. Symptom-based diagnostic table

| Symptom | What to inspect |
| --- | --- |
| First page empty or starts too late | 1-based UI, repeated index conversion, confusing page with offset |
| Displayed size exceeds row count on last page | Distinguish `size` from `numberOfElements` |
| Right content, inflated total | Count missing filters or counting joined rows |
| Total equals current page element count | Constructing `PageImpl` manually with wrong total |
| Metadata changes after `map` | Post-query filtering/deduplication or rebuilding `Page` incorrectly |
| No `COUNT` seen in logs | Total inference optimization, query cache, or actual execution path |
| Records repeat across pages on static data | Non-deterministic sort, order conflict, or wrong boundary |
| Records repeat/disappear under concurrent writes | Offset shift or sort/filter changed between reads |
| Sort reports missing property | Confusing column name with property/alias or wrong return type |
| First record dropped when scrolling | Using `offset(0)` instead of initial `offset()` |
| Scroll re-reads end of previous `Window` | Taking position at first element instead of last processed element |
| Keyset loses rows sharing timestamp | Missing tie-breaker key or mutated/rounded key |
| Keyset cannot build position | Projection missing sort key, null key, or unsupported query |
| Cursor broken only after filter change | Reusing a position from an older query |
| Query works on one store but not another | Differences in API support, collation, counting, or mapping |

When reading logs, keep relevant bind parameters, actual filters, `ORDER BY` clauses, and limit/offset. For custom counts, inspect the count statement separately rather than only the content query.

Do not increase page size or return all data to mask the bug. That may hide the symptom while leaving the pagination contract broken.

## 12. Workflow to pinpoint and fix the real cause

1. State the expected result set and the unit of one element: root, projection, or group.
2. Verify filter, page number, size, sort, and position after every conversion step.
3. Use a small fixture with duplicate sort keys and non-matching filter records.
4. Cross-check the content query against the count query or total-inference logic.
5. For scrolling, distinguish initial position from element positions, then verify continuation keys.
6. Separate static data from concurrent mutations so two causes are not mixed.
7. Keep regression tests covering content, metadata, and ID sequences across reads.

Accurate results require a consistent contract from query to caller. `Page` does not fix a broken count by itself, `Sort` does not freeze data, and `ScrollPosition` does not automatically encode every condition of an application query. Once the role of each abstraction and store capability is clear, discrepancies can typically be reproduced and fixed at the right layer.
