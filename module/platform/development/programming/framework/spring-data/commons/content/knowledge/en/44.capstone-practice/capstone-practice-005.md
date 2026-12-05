# Adding Sort, Page, Slice, and Store-Supported Scrolling

## Objectives and Scope

This practice adds bounded data-reading patterns to a product catalog. You must choose contracts based on client needs, apply explicit ordering, and implement scrolling only when the store module genuinely supports it.

Spring Data Commons provides `Sort`, `Pageable`, `Page`, `Slice`, `Window`, and `ScrollPosition`. Query generation and execution still belong to the store module.

After completing this practice, you should be able to explain:

- Why a query must have deterministic ordering when paginating.
- When a client needs `Page` and when `Slice` suffices.
- How offset-based `Window` differs from keyset-based `Window`.
- How to continue from the last result without duplicating items on a static dataset.
- What must change if a store does not support a scrolling signature.
- How to verify contents, metadata, and input boundaries.

The reference branch uses JPA with derived queries and module-supported projections. The code snippets form a practice skeleton; the project still requires application configuration, a test database, schema, and compatible dependencies.

## 1. Problem Statement and Output Contracts

The catalog needs to serve three use cases:

| Need | Contract |
|---|---|
| Admin table requiring total count | `Page` |
| List with a "load more" button, no total needed | `Slice` |
| Sequential traversal from last read position | `Window`, if supported by store |

Add a preview query limited to at most five products to practice `Sort` without creating an endpoint that loads the entire dataset.

Input rules for this exercise:

- `Category` must have a value.
- Page index starts at `0`.
- Page size ranges from `1` to `100`.
- Maximum page index is `1000` for page-numbered endpoints.
- Sorting allows only `id`, `title`, `price`, or `createdAt`.
- Direction accepts only `asc` or `desc`.
- When the primary sort key is not `id`, append `id ASC` as a tie-breaker.
- The keyset scrolling branch uses fixed ordering `createdAt DESC, id DESC`.
- Do not allow clients to enable unpaged requests via query parameters.

These limits are decisions of this practice exercise, not all Spring Data Web defaults.

## 2. Checking Store Capabilities Before Adding Methods

Before registering repositories, list a capability table for your implementation branch:

| Capability | Must verify |
|---|---|
| Derived query by category | Module generates a query on the corresponding property |
| Dynamic `Sort` | Properties and sort directions are supported |
| `Pageable` returning `Page` | Content and total match the query |
| `Pageable` returning `Slice` | `hasNext` is accurate without requiring total |
| `CatalogRow` projection | Result type maps accurately |
| `Window` with `ScrollPosition` | Query type and module version support scrolling |
| Keyset | Sort, key types, and projection satisfy module requirements |

Simply having the `Window` class on the classpath is not enough to conclude the store supports every scrolling query.

If the branch does not support `Window`:

- Keep `Page` or `Slice` if those capabilities are supported.
- Do not register an invalid `Window` query method just to make APIs look uniform.
- Clearly document that cursor functionality is absent in that branch.
- If a custom adapter is needed, design and test the semantics of that adapter separately.

Do not fake a cursor by renaming a page number to a token and describing it as keyset scrolling.

## 3. Reference Data Model

Minimal JPA entity:

```java
import java.math.BigDecimal;
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "catalog_item")
public class CatalogItem {

    @Id
    private Long id;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private Instant createdAt;

    protected CatalogItem() {
    }

    public CatalogItem(
            Long id,
            String category,
            String title,
            BigDecimal price,
            Instant createdAt) {
        this.id = id;
        this.category = category;
        this.title = title;
        this.price = price;
        this.createdAt = createdAt;
    }

    public Long getId() {
        return id;
    }

    public String getCategory() {
        return category;
    }

    public String getTitle() {
        return title;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

IDs in the fixture are explicitly assigned so expected results are easy to verify. A real application's ID assignment policy may differ and requires appropriate mapping.

Projection used for read operations:

```java
import java.math.BigDecimal;
import java.time.Instant;

public interface CatalogRow {

    Long getId();

    String getTitle();

    BigDecimal getPrice();

    Instant getCreatedAt();
}
```

The projection includes both `id` and `createdAt` because the keyset branch needs those values to construct the continuation position.

Do not strip required keys from the projection at the query layer. Once the repository has the required data and position, the HTTP layer can map the content into a public DTO.

## 4. Fixtures Capable of Detecting Sort and Offset Bugs

Use the dataset:

| ID | Category | Title | Price | CreatedAt |
|---:|---|---|---:|---|
| 101 | book | A | 10.00 | 2026-01-01T00:00:00Z |
| 102 | book | B | 20.00 | 2026-01-01T00:00:00Z |
| 103 | book | C | 20.00 | 2026-01-02T00:00:00Z |
| 104 | book | D | 30.00 | 2026-01-02T00:00:00Z |
| 105 | book | E | 40.00 | 2026-01-03T00:00:00Z |
| 201 | accessory | Other | 1.00 | 2026-01-04T00:00:00Z |

Expected order:

```text
book, price ASC, id ASC:
    101, 102, 103, 104, 105

book, createdAt DESC, id DESC:
    105, 104, 103, 102, 101
```

The dataset includes:

- Two records with identical `price`.
- Two groups with identical `createdAt`.
- One record in another category with a lower price to catch missing filter predicates.
- Five matching items so the final page is partial when `size` is 2.

Do not rely on insertion order as proof that the query sorts properly. Deliberately insert fixtures out of expected order so tests easily catch missing `ORDER BY` clauses.

## 5. Read Repository with Sort, Page, and Slice

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.Repository;

public interface CatalogReadRepository
        extends Repository<CatalogItem, Long> {

    List<CatalogRow> findTop5ByCategory(
            String category,
            Sort sort);

    Page<CatalogRow> findByCategory(
            String category,
            Pageable pageable);

    Slice<CatalogRow> findAllByCategory(
            String category,
            Pageable pageable);
}
```

Three methods serve three distinct contracts:

- Preview bounded to at most 5 items.
- `Page` with total count.
- `Slice` with navigation info but no total count.

The name `findAllByCategory` gives a distinct signature for the `Slice`-returning query. The filter predicate remains `category`.

Do not pass both `Pageable` and `Sort` as overlapping parameters to the same query method. For `Page` and `Slice`, put `Sort` inside `PageRequest`.

The interface only exposes the read contracts needed in this exercise. It does not automatically configure access permissions or read-only transactions.

## 6. Building Sort from an Allowlisted Field List

```java
import java.util.Set;

import org.springframework.data.domain.Sort;

public final class CatalogSortPolicy {

    private static final Set<String> FIELDS =
            Set.of("id", "title", "price", "createdAt");

    private CatalogSortPolicy() {
    }

    public static Sort build(
            String field,
            String direction) {

        if (!FIELDS.contains(field)) {
            throw new IllegalArgumentException(
                    "Unsupported sort field");
        }

        Sort.Direction order = switch (direction) {
            case "asc" -> Sort.Direction.ASC;
            case "desc" -> Sort.Direction.DESC;
            default -> throw new IllegalArgumentException(
                    "Unsupported sort direction");
        };

        Sort sort = Sort.by(new Sort.Order(order, field));

        if (!"id".equals(field)) {
            sort = sort.and(Sort.by(Sort.Order.asc("id")));
        }

        return sort;
    }
}
```

The request-handling layer must assign defaults and validate missing or `null` parameters before calling the policy above.

For example, the default for a paged endpoint could be `price ASC`; the scrolling branch still uses its own fixed order as documented.

Do not pass arbitrary strings like `customer.secret` or any unvalidated property path from the client straight into the repository.

If API field names differ from storage property names, replace the direct name set with an allowlisted mapping table. Do not let entity refactoring accidentally break public contracts.

The secondary `id` key makes ordering deterministic on a static dataset. It does not preserve identical results across requests if underlying data is changing.

## 7. Adding a Service for Page and Slice

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class CatalogReadService {

    private final CatalogReadRepository catalog;

    public CatalogReadService(
            CatalogReadRepository catalog) {
        this.catalog = catalog;
    }

    public Page<CatalogRow> page(
            String category,
            int page,
            int size,
            String sortField,
            String direction) {

        return catalog.findByCategory(
                requireCategory(category),
                request(page, size, sortField, direction));
    }

    public Slice<CatalogRow> slice(
            String category,
            int page,
            int size,
            String sortField,
            String direction) {

        return catalog.findAllByCategory(
                requireCategory(category),
                request(page, size, sortField, direction));
    }

    private Pageable request(
            int page,
            int size,
            String field,
            String direction) {

        if (page < 0 || page > 1000) {
            throw new IllegalArgumentException(
                    "Page is outside the allowed range");
        }

        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Size is outside the allowed range");
        }

        Sort sort = CatalogSortPolicy.build(field, direction);

        return PageRequest.of(page, size, sort);
    }

    private String requireCategory(String category) {
        if (category == null || category.isBlank()) {
            throw new IllegalArgumentException(
                    "Category is required");
        }

        return category.strip();
    }
}
```

The exceptions here represent preconditions for the example service. The HTTP layer must translate input errors properly according to the application contract; do not catch every `IllegalArgumentException` from any layer and assume all of them are client errors.

Web tests should also verify that invalid requests never invoke the data layer.

Do not take `size` from a client and silently fall back to `Pageable.unpaged` when `size` exceeds limits. Out-of-bounds values must be handled according to the chosen policy.

## 8. Designing Separate JSON Responses for Page and Slice

Example DTOs:

```java
import java.math.BigDecimal;

public record CatalogItemResponse(
        Long id,
        String title,
        BigDecimal price) {
}
```

```java
import java.util.List;

public record CatalogPageResponse(
        List<CatalogItemResponse> items,
        int page,
        int size,
        long totalElements,
        int totalPages,
        boolean hasNext) {
}
```

```java
import java.util.List;

public record CatalogSliceResponse(
        List<CatalogItemResponse> items,
        int page,
        int size,
        boolean hasNext) {
}
```

Mapping steps:

```text
Page:
    map content to CatalogItemResponse
    keep number, size, totalElements, totalPages, hasNext

Slice:
    map content to CatalogItemResponse
    keep number, size, hasNext
    do not fabricate total
```

Example first `Page` with `price ASC`, size 2:

```json
{
  "items": [
    {"id": 101, "title": "A", "price": 10.00},
    {"id": 102, "title": "B", "price": 20.00}
  ],
  "page": 0,
  "size": 2,
  "totalElements": 5,
  "totalPages": 3,
  "hasNext": true
}
```

A `Slice` at the same position can share the same `items` and `hasNext` without `totalElements` or `totalPages`.

If the client genuinely needs totals, do not replace `Page` with `Slice` and assign `total` to the number of items read so far.

## 9. Verifying Boundary Pages and Empty Results

With category `book`, `price ASC`, `id ASC`, and size 2:

| Page index | IDs | Item count | Total | Has next |
|---:|---|---:|---:|---|
| 0 | 101, 102 | 2 | 5 | true |
| 1 | 103, 104 | 2 | 5 | true |
| 2 | 105 | 1 | 5 | false |
| 3 | Empty | 0 | 5 | false |

No matching category on page 0:

```text
items = []
totalElements = 0
totalPages = 0
hasNext = false
```

Out-of-range page in category `book`:

```text
items = []
page = 3
totalElements = 5
totalPages = 3
hasNext = false
```

Both situations are empty but mean different things. Response mapping must not overwrite the total of an out-of-range page with `0`.

For `Slice`, verify content and `hasNext`; do not invoke total getters that the contract does not provide.

Also add a case where the result set has an exact multiple of `size` items: a full slice can still be the final slice.

## 10. Adding a Scrolling Repository on Supported Branches

Register the interface only after confirming that the module and query type support it:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

public interface CatalogScrollRepository
        extends Repository<CatalogItem, Long> {

    Window<CatalogRow>
            findFirst2ByCategoryOrderByCreatedAtDescIdDesc(
                    String category,
                    ScrollPosition position);
}
```

`First2` is chosen so even a small fixture produces multiple windows. For real workloads, choose an appropriate bounded limit and update the query/contract accordingly.

Requirements for the keyset branch:

- `createdAt` and `id` are non-null.
- Fixed sort `createdAt DESC, id DESC`.
- Projection includes both keys.
- Query receives the exact same `category` on every continuation call.
- Module can extract and apply keyset positions for this signature.

If scrolling configuration is optional, isolate the corresponding repository registration scope. A service-level feature flag is insufficient if an unsupported repository method is still scanned and instantiated.

In setups with multiple package scans, ensure another broad scan does not accidentally re-register the optional branch.

Do not annotate a real scrolling repository with `@NoRepositoryBean` and treat it as a working implementation; that annotation simply excludes it from standalone repository bean creation.

## 11. Iterating Keyset Windows from the Initial Position

Internal processing example:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

public void visitBooks() {
    ScrollPosition position = ScrollPosition.keyset();

    while (true) {
        Window<CatalogRow> window =
                scrolling.findFirst2ByCategoryOrderByCreatedAtDescIdDesc(
                        "book",
                        position);

        if (window.isEmpty()) {
            break;
        }

        for (CatalogRow row : window.getContent()) {
            processOne(row);
        }

        if (!window.hasNext()) {
            break;
        }

        position = window.positionAt(window.size() - 1);
    }
}
```

This snippet assumes `scrolling` is injected and `processOne` is defined.

Expected windows on the static fixture:

```text
Window 1:
    105, 104
    hasNext = true

Window 2:
    103, 102
    hasNext = true

Window 3:
    101
    hasNext = false
```

The continuation position is the position after the last item read, not a new page index.

Never call `positionAt(-1)` on an empty window. Never capture a position from an unprocessed item and treat it as a completed checkpoint.

### If Choosing Offset Scrolling

`Window` can also be used with an offset position when supported by the module. It remains offset-based scrolling and does not become keyset scrolling merely because the return type is `Window`.

Distinguish the initial offset position from a position pointing to a specific offset. Because positions are exclusive, do not assume `ScrollPosition.offset()` and `ScrollPosition.offset(0)` start at the exact same spot.

## 12. Understanding Continuation Predicates and Indexes

With `createdAt DESC, id DESC`, continuing after key `(T, I)` has the conceptual form:

```sql
WHERE category = :category
  AND (
      created_at < :last_created_at
      OR (
          created_at = :last_created_at
          AND id < :last_id
      )
  )
ORDER BY created_at DESC, id DESC
```

Result limiting follows backend syntax; the module framework performs the translation when the query is supported.

An index to evaluate on an appropriate database could be:

```sql
CREATE INDEX idx_catalog_category_created_id
ON catalog_item (category, created_at DESC, id DESC);
```

This is a design example, not proof that the index is guaranteed optimal for every workload.

Inspect execution plans, category selectivity, and other predicates. If multi-tenant, include the tenant in the actual access predicate and evaluate the corresponding index.

Dynamic sorting by `price` may require a different indexing strategy than scrolling by `createdAt`. Do not assume one index serves every sort criterion allowed by the endpoint well.

## 13. Exposing Scrolling Over HTTP Without Leaking Internal Contracts

A cursor endpoint can look like:

```text
GET /catalog/scroll?category=book

GET /catalog/scroll?category=book&cursor=opaque-token
```

Illustrative response for the first window:

```json
{
  "items": [
    {"id": 105, "title": "E", "price": 40.00},
    {"id": 104, "title": "D", "price": 30.00}
  ],
  "hasNext": true,
  "nextCursor": "opaque-token"
}
```

The HTTP adapter must:

1. Use the initial keyset position when no cursor is supplied.
2. Decode or look up the cursor per the application's contract.
3. Verify the cursor matches the `category` and fixed sort.
4. Call the repository with the accepted position.
5. Extract the position from the last item when generating the next cursor.
6. Return an empty or absent `nextCursor` per the documented contract when data is exhausted.

Do not arbitrarily serialize `ScrollPosition` and treat it as a stable public API format.

Cursors should be bound to the query, format version, and relevant access scope. You can use server-side reference tokens or integrity-checked tokens. Plain Base64 does not ensure token data has not been tampered with.

Cursors do not replace authorization. Every request must still enforce tenant and access permissions from a trusted source.

In this practice exercise, the cursor codec is something you implement and test in the adapter; the internal loop shown earlier does not automatically complete this HTTP endpoint.

## 14. Integration Tests for the Reference Branch

The tests below target a JPA configuration confirmed to support both read and scrolling repositories. On a branch without scrolling support, separate the `Window` tests from the baseline suite and do not register that repository.

Fixture skeleton:

```java
import java.math.BigDecimal;
import java.time.Instant;

import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Sort;
import org.springframework.data.domain.Window;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("catalog-repository-test")
@Transactional
class CatalogPaginationTest {

    @Autowired
    CatalogReadRepository reads;

    @Autowired
    CatalogScrollRepository scrolling;

    @Autowired
    EntityManager entityManager;

    private final Sort priceOrder = Sort.by(
            Sort.Order.asc("price"),
            Sort.Order.asc("id"));

    @BeforeEach
    void seed() {
        entityManager.createQuery(
                "delete from CatalogItem")
                .executeUpdate();
        entityManager.clear();

        persist(105L, "book", "E", "40.00", "2026-01-03");
        persist(102L, "book", "B", "20.00", "2026-01-01");
        persist(201L, "accessory", "Other", "1.00", "2026-01-04");
        persist(101L, "book", "A", "10.00", "2026-01-01");
        persist(104L, "book", "D", "30.00", "2026-01-02");
        persist(103L, "book", "C", "20.00", "2026-01-02");

        entityManager.flush();
        entityManager.clear();
    }

    private void persist(
            Long id,
            String category,
            String title,
            String price,
            String date) {

        entityManager.persist(new CatalogItem(
                id,
                category,
                title,
                new BigDecimal(price),
                Instant.parse(date + "T00:00:00Z")));
    }

    @Test
    void previewUsesFilterAndStableSort() {
        var rows = reads.findTop5ByCategory(
                "book",
                priceOrder);

        assertThat(rows)
                .extracting(CatalogRow::getId)
                .containsExactly(101L, 102L, 103L, 104L, 105L);
    }

    @Test
    void middlePageHasExpectedContentAndTotal() {
        Page<CatalogRow> page = reads.findByCategory(
                "book",
                PageRequest.of(1, 2, priceOrder));

        assertThat(page.getContent())
                .extracting(CatalogRow::getId)
                .containsExactly(103L, 104L);

        assertThat(page.getNumber()).isEqualTo(1);
        assertThat(page.getSize()).isEqualTo(2);
        assertThat(page.getTotalElements()).isEqualTo(5);
        assertThat(page.getTotalPages()).isEqualTo(3);
    }

    @Test
    void finalSliceHasNoNextSlice() {
        var slice = reads.findAllByCategory(
                "book",
                PageRequest.of(2, 2, priceOrder));

        assertThat(slice.getContent())
                .extracting(CatalogRow::getId)
                .containsExactly(105L);

        assertThat(slice.hasNext()).isFalse();
    }

    @Test
    void emptyPageBeyondTheEndKeepsTotal() {
        var page = reads.findByCategory(
                "book",
                PageRequest.of(3, 2, priceOrder));

        assertThat(page.getContent()).isEmpty();
        assertThat(page.getTotalElements()).isEqualTo(5);
        assertThat(page.getTotalPages()).isEqualTo(3);
    }
}
```

The test profile must point to a dedicated database, appropriate schema, and isolated data. Never run fixture cleanup against real application data.

Flushing and clearing forces queries to re-read from storage rather than merely observing objects already in the persistence context.

These examples test queries within a single test transaction. They do not automatically verify behavior across multiple requests with concurrent writes.

## 15. Verifying Window Without Duplicates or Gaps on Static Data

Add the following test to the class for the scrolling-supported branch:

```java
@Test
void keysetWindowsVisitEveryMatchingItemOnce() {
    java.util.List<Long> ids =
            new java.util.ArrayList<>();

    ScrollPosition position = ScrollPosition.keyset();

    int windowsRead = 0;

    while (true) {
        Window<CatalogRow> window =
                scrolling.findFirst2ByCategoryOrderByCreatedAtDescIdDesc(
                        "book",
                        position);

        windowsRead++;

        assertThat(windowsRead)
                .as("Scrolling must make progress")
                .isLessThanOrEqualTo(4);

        if (window.isEmpty()) {
            break;
        }

        assertThat(window.size()).isLessThanOrEqualTo(2);

        window.getContent().stream()
                .map(CatalogRow::getId)
                .forEach(ids::add);

        if (!window.hasNext()) {
            break;
        }

        position = window.positionAt(window.size() - 1);
    }

    assertThat(ids)
            .containsExactly(105L, 104L, 103L, 102L, 101L);

    assertThat(ids).doesNotHaveDuplicates();
}
```

Capping the loop count in the test catches non-advancing continuations instead of letting the test loop forever. Expected results still come from the fixture, not generated by the query under test.

Additional cases to cover:

- Category with no results.
- Matching set fitting into exactly one full window.
- Multiple records sharing the same `createdAt`.
- Invalid cursor.
- Cursor reused with a different category.
- Expired cursor if the application defines expiration rules.
- Branch without scrolling support does not accidentally register the `Window` query.

In HTTP-layer cursor tests, use the real codec or a separately tested adapter. A mock codec always returning the initial position does not verify continuation.

## 16. Web and Validation Testing Separated from Repositories

Repository integration tests do not verify query parameters or HTTP JSON.

The web test suite should verify:

| Request or result | Key assertion |
|---|---|
| Missing page/size | Uses documented defaults |
| Negative page, size 0, or size over 100 | Handled properly before querying |
| Disallowed sort property | Arbitrary string never reaches repository |
| Sort `price ASC` | Service receives appended `id ASC` |
| Final page with only one item | `size` still reflects requested page size |
| No results | `items` is an empty array |
| Out-of-range page | `Page` total is not reset to `0` |
| `Slice` | No fabricated total metadata |
| Cursor request | Cannot alter sort or filter outside the contract |
| Branch without scrolling | API reflects actual capability per design |

If using Spring Data web resolvers, test the real configuration. Resolvers may normalize certain inputs instead of automatically returning HTTP 400; your application's rejection policy must be enforced in the right place.

`MockMvc` or an equivalent web testing tool verifies parameter binding and response serialization. Calling service methods directly with a manually constructed `PageRequest` does not test query parameter translation.

## 17. Comparing Costs Across Branches

For the same category and representative data, observe:

- Query fetching the content.
- Work required to determine `Page` totals.
- Offset growth as page index increases.
- Keyset predicate for `Window`.
- Fields fetched by the projection.
- Connection hold time and memory footprint.

Conclusions to avoid:

```text
Page always runs exactly two queries.
Slice is always fast at every depth.
Window always uses keyset.
Projection always reads only a few columns.
Small page size means the backend only processes a few records.
```

`Page` can optimize away count queries in certain cases. `Slice` using `PageRequest` still uses offsets. `Window` using offset positioning still pays the cost of skipping prior items.

Keyset pagination with an appropriate index can improve deep traversal, but it does not replace inspecting execution plans and filter predicates.

Do not take a single measurement on a six-record fixture and draw conclusions about production performance. Small fixtures verify correctness; large, representative workloads evaluate cost.

## 18. Changing Data and Checkpoints

Expected orders in this lesson assume a static dataset.

When data changes:

- Inserts/deletes before the current offset can shift items across pages.
- Updating `createdAt` can shift an item's position in keyset order.
- Count queries and content queries may observe different states.
- Old cursors may no longer align with current filters or access permissions.

When using scrolling for a job with side effects, define what a checkpoint represents:

```text
Read up to here
```

differs from:

```text
Processed and durably recorded up to here
```

A process stopping after processing but before checkpointing can cause items to be reprocessed. `Window` does not automatically provide exactly-once guarantees.

If a fixed dataset snapshot is required, design snapshots, cutoffs, or job-selection mechanics suited to the backend and business domain. A unique sort key alone does not create a snapshot.

## 19. Practice Completion Criteria

The practice is complete when you can demonstrate:

- Sort fields are chosen exclusively from the allowlisted contract.
- Queries include a secondary tie-breaker key to handle duplicate values.
- `Page` preserves accurate totals and metadata on boundary pages.
- `Slice` provides accurate `hasNext` without fabricating totals.
- Previews have an explicit bound.
- The `Window` branch is registered only in supported configurations.
- Initial positions and continuations are used properly.
- Traversing the full static fixture produces no duplicates, no gaps, and terminates.
- HTTP cursors are validated against query context and access permissions.
- Tests exist at both web and repository layers for their respective responsibilities.
- Cost evaluation distinguishes count queries, offsets, and keyset traversal.

You do not need to use every abstraction on the same endpoint. Each branch exists to serve a specific client need.

## 20. Takeaways

`Sort` defines ordering. `Page` serves needs requiring total counts. `Slice` provides content and forward navigation. `Window` represents a result chunk with a scroll position, while deep-traversal efficiency depends on offset vs. keyset strategy and store capabilities.

A complete practice connects these abstractions with validation, DTOs, real queries, and edge cases. Choosing the right supported capability matters more than forcing every repository to share an identical list of methods.
