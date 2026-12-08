# Pagination, Filtering, and Sorting at the Right Layer

In the **MODEL_VIEW_CONTROLLER** module, data lists appear across many screens: book tables, transaction histories, order lists, or reports. As record counts grow, loading all data into the browser and filtering or paginating there increases response time, bandwidth, and memory consumption. If the Controller processes records one by one, sorts them, or slices pages after loading all data, responsibilities across layers also become blurred.

This lesson belongs to the **Performance** chapter. The focus is on placing **pagination, filtering, and sorting at the right layer** in the MVC flow: the View sends criteria; the Controller binds and validates the contract; the application service normalizes the query and applies authorization scope; the repository/query layer translates criteria into a query; and the database executes filtering, sorting, and limiting. The lesson also compares offset pagination with keyset pagination, shows how to build safe APIs, and highlights points that directly impact performance.

## 1. Why Must They Live at the Right Layer?

Suppose a library management system has 500,000 books. A user opens the list page and wants to see 25 books in the "Programming" category, sorted by newest publication date.

An inappropriate approach is:

1. The Controller loads all 500,000 records.
2. Converts all entities into display objects.
3. Filters by category in Java.
4. Sorts the list in memory.
5. Extracts the 25 elements for the current page.
6. Returns the result to the View.

This forces the application to read and transform vast amounts of data the user does not need. It can also trigger unintended ORM relationship loading, cause N+1 queries, and exhaust server memory.

A better approach sends the criteria to the query layer and lets the database perform the work close to where the data is stored:

~~~sql
SELECT id, title, author_name, published_at
FROM books
WHERE category = :category
ORDER BY published_at DESC, id ASC
LIMIT :page_size
OFFSET :offset;
~~~

The database returns only the required slice of results. The Controller does not need to know the SQL statement; the View does not need to receive hundreds of thousands of records to slice the list itself.

### 1.1. Separation of Responsibilities in MVC

| Layer | Responsibility | Should Not Do |
|---|---|---|
| View | Collect criteria, display filters, page links, and sort order | Load large datasets and filter/sort locally |
| Controller | Bind query parameters, validate, convert to query object, select response/view | Write SQL or implement data pagination algorithms |
| Application Service | Apply permissions, tenant scope, defaults, limits, and orchestrate query use case | Depend on HTML details or iterate through all data manually |
| Repository / Query Adapter | Build parameterized queries, projections, and pagination | Accept raw column names or arbitrary SQL fragments directly from the client |
| Database | Filter, sort, limit results, and run count when needed | Handle UI labels or button presentation |

Exact boundaries can vary by application scale. A small application might let the service call a Spring Data repository directly; a large application might introduce a dedicated query service and query adapter. What matters is keeping each layer focused on its proper role.

## 2. List Query Flow

A list request typically carries parameters such as keyword, category, status, page, size, sort, and direction. The Controller converts them into a well-defined query object and calls the application service.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant View as View
    participant C as MVC Controller
    participant App as Application Service
    participant Repo as Query Repository
    participant DB as Database

    User->>View: Choose filters, page, and sort order
    View->>C: GET /books?category=...&page=...&size=...&sort=...
    C->>C: Bind and validate parameters
    C->>App: SearchBooksQuery
    App->>App: Apply permissions, tenant, and limits
    App->>Repo: Search by criteria
    Repo->>DB: WHERE + ORDER BY + LIMIT/OFFSET
    DB-->>Repo: Only requested slice of results
    Repo-->>App: Result Page/Slice
    App-->>C: Use case result
    C-->>View: ViewModel or response DTO
    View-->>User: List and navigation
~~~

Key principle: **filtering and sorting must be applied before the database limits the page**. If you take a page first and filter afterward, results can be incomplete, total page counts will be wrong, and pages will not reflect a consistent dataset.

### 2.1. A Query Object Represents Read Intent

Avoid passing scattered individual parameters across every layer when they describe one search request. Create a query object instead:

~~~java
public record SearchBooksQuery(
    String keyword,
    String category,
    BookStatus status,
    int page,
    int size,
    BookSortField sortBy,
    SortDirection direction
) {}

public enum BookSortField {
    TITLE,
    AUTHOR,
    PUBLISHED_AT
}

public enum SortDirection {
    ASC,
    DESC
}
~~~

The query object captures the application-layer query contract. It does not need HTML input names or URL details. The Controller translates the HTTP protocol into this type; the application service applies rules and invokes the query repository.

### 2.2. Defaults and Limits

A request may omit page, size, or sort. The server should enforce consistent defaults and cap the maximum page size.

For example:

- Default page: first page.
- Default size: 20 records.
- Maximum size: 100 records.
- Default sort: creation date descending, then ID ascending.
- Keyword trimmed and length-bounded.
- Status filter accepts only supported enum values.

Do not allow clients to request size = 100,000 merely because the API accepts an integer. Capping page size is part of resource protection and must be enforced on the server.

## 3. What Is Pagination?

Pagination divides a result set into smaller chunks so users can browse piece by piece. Rather than returning all data, the server returns one page or slice of results along with the navigation metadata needed.

A page-style response might contain:

~~~json
{
  "items": [
    {
      "id": "book-101",
      "title": "System Design"
    }
  ],
  "page": 0,
  "size": 20,
  "totalElements": 137,
  "totalPages": 7,
  "hasNext": true,
  "hasPrevious": false
}
~~~

This is an illustrative response. The API must clearly document whether page is zero-based or one-based, whether totalElements is exact, and how data may change between requests.

### 3.1. Offset Pagination (Page-Number Pagination)

Offset pagination typically uses a page index and page size. With zero-based page indices:

\[
\text{offset} = \text{page} \times \text{size}
\]

If the UI displays one-based page numbers:

\[
\text{offset} = (\text{pageNumber} - 1) \times \text{pageSize}
\]

For example, with page = 3 and size = 20 using zero-based indexing, the database skips the first 60 records and returns up to the next 20 records.

~~~sql
SELECT id, title, published_at
FROM books
WHERE category = :category
ORDER BY published_at DESC, id ASC
LIMIT :size OFFSET :offset;
~~~

Advantages:

- Easy to understand and implement.
- Users can jump directly to a specific page number.
- Fits admin screens that need total page counts and first/last navigation.
- Supported by nearly all DBMSs and frameworks.

Limitations:

- As offset grows larger, the database may have to read and discard many rows before returning results.
- Rows inserted or deleted between requests can cause items to shift across pages.
- Running a count query for total elements can be expensive on large datasets.
- Deep pages can become slow even though each page returns only a small number of records.

Offset pagination fits moderate-sized lists, page-jumping requirements, and relatively stable ordering. For very large tables or continuous "load more" feeds, consider keyset pagination.

### 3.2. Cursor Pagination (Keyset Pagination)

Keyset pagination uses values from the last record of the previous page as a bookmark to fetch the next slice. Rather than asking the database to skip thousands of rows, the query asks for rows strictly after the sort marker.

Suppose we sort by publication date descending and ID ascending. The cursor stores the pair of values from the last item, such as publishedAt and id.

~~~sql
SELECT id, title, published_at
FROM books
WHERE category = :category
  AND (
      published_at < :last_published_at
      OR (
          published_at = :last_published_at
          AND id > :last_id
      )
  )
ORDER BY published_at DESC, id ASC
LIMIT :size;
~~~

Comparison predicates must match the sort order exactly. When sorting by multiple columns, nullable columns, or mixed ASC/DESC directions, the cursor expression must be designed accordingly; a single naive comparison will not work for every case.

Advantages:

- Avoids the cost of skipping huge numbers of rows on deep pages.
- Generally more stable when new records are inserted ahead of the cursor.
- Suits "Load more" buttons, feeds, and continuous data streams.
- Can leverage indexes aligned with the sort columns.

Limitations:

- Hard to jump directly to page 50.
- Requires a cursor and deterministic ordering rules.
- Computing total page count is not as natural as with offset.
- Requires careful handling when sort values change or contain nulls.

### 3.3. Cursors Require a Unique Ordering

If you sort only by publishedAt, multiple books may share the exact same publication timestamp. The database does not guarantee a deterministic order among records with identical sort values. Therefore, add a unique tie-breaker column such as id:

~~~sql
ORDER BY published_at DESC, id ASC
~~~

The ID establishes a deterministic order whenever published_at ties. This tie-breaker rule must also be reflected in the cursor predicate.

If the sort key can be null, explicitly specify nulls first or nulls last and encode that policy into the cursor predicate. A simpler approach is choosing non-null sort columns or normalizing sort values.

### 3.4. Choosing Offset vs. Keyset

| Requirement | Offset | Keyset |
|---|---|---|
| Jump directly to any page | Suitable | Inconvenient |
| "Load more" button | Usable | Very suitable |
| Deep pages on large tables | Can be slow | Usually more efficient |
| Display total page count | Convenient when count is available | Usually unnecessary or computed separately |
| Continuous new inserts | Can suffer page drift | More stable with an anchored cursor |
| Implementation simplicity | Simpler | More complex |
| Broad custom sort options | Easier to manage | Requires building cursor logic per sort order |

No single method fits every screen. Choose based on data scale, user navigation patterns, update frequency, and total-count requirements.

## 4. Filtering Must Happen Before Pagination

Filtering selects the subset matching given conditions. Common criteria include:

- Keywords in title or author name.
- Category, status, or resource type.
- Creation date or publication date ranges.
- Price or quantity ranges.
- Current owner or tenant.
- Combinations of multiple conditions.

Logically correct query flow:

~~~mermaid
flowchart TD
    A["Receive query criteria"] --> B["Validate and normalize"]
    B --> C["Add permission and tenant predicates"]
    C --> D["Database filters via WHERE"]
    D --> E["Sort via ORDER BY"]
    E --> F["Limit page or cursor"]
    F --> G["Select needed projection"]
    G --> H["Return results to View"]
~~~

Databases may choose different internal execution plans, but the query contract must ensure all filter predicates apply to the entire dataset before limiting the result slice.

### 4.1. Never Filter After Fetching a Page

Suppose the database holds 1,000 books. The server fetches the first 20 books and then filters category = PROGRAMMING in Java. If only 3 of those 20 books belong to that category, the server returns 3 items even though many more programming books remain on subsequent pages.

This breaks pagination semantics: the page is underfilled despite matching records existing, totalElements is wrong, and users may miss records. Push the category predicate into the query before applying limit/offset.

### 4.2. Combining Multiple Filters

When users select category, status, and a date range, the query repository should combine the predicates:

~~~sql
SELECT id, title, status, created_at
FROM books
WHERE tenant_id = :tenant_id
  AND category = :category
  AND status = :status
  AND created_at >= :from_date
  AND created_at < :to_date_exclusive
ORDER BY created_at DESC, id ASC
LIMIT :size OFFSET :offset;
~~~

In this example, tenant_id comes from the server-side authentication context. Do not trust a tenant value supplied by the client as authorization proof.

For date ranges, an exclusive upper bound (to_date_exclusive) less than the start of the next day typically expresses a full day more cleanly than adding an end-of-day timestamp whose precision varies by database.

### 4.3. Substring Search and Wildcards

Keyword searches often use LIKE or full-text search. Distinguish literal user characters from wildcard characters like % and _. If the contract intends a literal substring search, escape wildcards and bind parameters properly.

Never concatenate raw client strings into SQL. Prepared statements or query parameters prevent SQL injection for values. However, column names and sort expressions cannot be protected by parameter binding alone; they require a separate allowlist.

~~~java
String escapeLike(String value) {
    return value
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_");
}
~~~

When using an escape helper, the SQL query must declare the matching escape character. Test with backslashes, percent signs, and underscores to avoid unexpected search behavior.

### 4.4. Normalizing and Bounding Filters

The application service or query converter can:

- Trim leading/trailing whitespace from keywords.
- Normalize category codes against an enum.
- Verify fromDate is not after toDate.
- Cap keyword length.
- Limit the number of values in list-based filters.
- Apply defaults for omitted filters.
- Ignore empty filters according to the published contract.

Do not accept thousands of values in a query parameter without bounds. A request with an oversized ID list can generate massive SQL or exceed database parameter limits.

## 5. Safe and Stable Sorting

Sorting determines the order of records in the filtered result set. Users commonly sort by name, creation date, price, or status.

~~~sql
SELECT id, title, published_at
FROM books
WHERE category = :category
ORDER BY published_at DESC, id ASC
LIMIT :size OFFSET :offset;
~~~

Sorting must run in the database when datasets are large. If you fetch one page and sort it in Java, the order only holds within those 20 fetched records, not across the entire result set.

### 5.1. Do Not Pass Arbitrary Client Column Names into SQL

A request might send sortBy = title and direction = asc. Never concatenate the client value directly into SQL:

~~~java
String sql = "SELECT * FROM books ORDER BY " + request.sortBy();
~~~

This can open SQL injection or expose internal non-public columns. Parameter binding does not apply to column names or ORDER BY keywords.

Instead, use an enum or allowlist:

~~~java
public enum BookSortField {
    TITLE,
    AUTHOR,
    PUBLISHED_AT
}

public enum SortDirection {
    ASC,
    DESC
}
~~~

Map the enum to persistence properties:

~~~java
private static final Map<BookSortField, String> SORT_COLUMNS = Map.of(
    BookSortField.TITLE, "title",
    BookSortField.AUTHOR, "authorName",
    BookSortField.PUBLISHED_AT, "publishedAt"
);

Sort toSort(BookSortField field, SortDirection direction) {
    String property = SORT_COLUMNS.get(field);

    Sort.Direction sortDirection =
        direction == SortDirection.ASC
            ? Sort.Direction.ASC
            : Sort.Direction.DESC;

    return Sort.by(sortDirection, property)
        .and(Sort.by(Sort.Direction.ASC, "id"));
}
~~~

If sortBy is invalid, the API can return 400 or fall back to the default sort as specified by the contract. Never silently map to an arbitrary internal column. Update the allowlist intentionally when the product adds new sort options.

### 5.2. Add a Unique Tie-Breaker

Sorting by a non-unique column can cause tied records to swap positions between requests. Always append a unique key as a tie-breaker, such as id.

~~~sql
ORDER BY title ASC, id ASC
~~~

Deterministic ordering is especially important for pagination. Without a tie-breaker, a record may repeat from the previous page or vanish from the next page even when the underlying data has not changed.

### 5.3. Define Null Handling and Collation

Specify how sorting treats null values, case sensitivity, diacritics, and database collation. For instance, sorting names under an accent-insensitive collation differs from sorting by Unicode code points.

Do not assume database sort order matches JavaScript sort order. If the server sorts, the server is the source of truth for ordering; the View simply renders the order received.

## 6. Example Structure in Spring MVC

A Controller should focus on binding, validation, and coordination. Example request using query parameters:

~~~java
public record BookListRequest(
    String keyword,
    String category,
    BookStatus status,
    @Min(1) Integer page,
    @Min(1) @Max(100) Integer size,
    BookSortField sortBy,
    SortDirection direction
) {}
~~~

The Controller converts the request into a query object:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final BookQueryService books;

    public BookController(BookQueryService books) {
        this.books = books;
    }

    @GetMapping
    public String list(
        @Valid @ModelAttribute BookListRequest request,
        BindingResult errors,
        Model model
    ) {
        if (errors.hasErrors()) {
            return "books/invalid-query";
        }

        var query = new SearchBooksQuery(
            request.keyword(),
            request.category(),
            request.status(),
            request.page() == null ? 1 : request.page(),
            request.size() == null ? 20 : request.size(),
            request.sortBy() == null
                ? BookSortField.PUBLISHED_AT
                : request.sortBy(),
            request.direction() == null
                ? SortDirection.DESC
                : request.direction()
        );

        var result = books.search(query);
        model.addAttribute("result", result);
        model.addAttribute("filters", request);
        return "books/list";
    }
}
~~~

In Spring MVC, BindingResult must appear immediately after the validated parameter. The example uses one-based pages for the UI; when converting to Spring Data's PageRequest, translate to zero-based indexing. Mapping and default logic can be extracted into a mapper or factory to keep the Controller concise.

### 6.1. Application Service Normalizes and Enforces Authorization

~~~java
@Service
public class BookQueryService {
    private final BookSearchRepository repository;
    private final CurrentUser currentUser;

    public BookQueryService(
        BookSearchRepository repository,
        CurrentUser currentUser
    ) {
        this.repository = repository;
        this.currentUser = currentUser;
    }

    public Page<BookSummary> search(SearchBooksQuery query) {
        int page = Math.max(query.page() - 1, 0);
        int size = Math.min(Math.max(query.size(), 1), 100);

        var criteria = new BookSearchCriteria(
            normalizeKeyword(query.keyword()),
            query.category(),
            query.status(),
            currentUser.tenantId()
        );

        return repository.search(criteria, page, size, query.sortBy(), query.direction());
    }

    private String normalizeKeyword(String keyword) {
        if (keyword == null || keyword.isBlank()) {
            return null;
        }
        return keyword.trim();
    }
}
~~~

This is an illustrative example. For public APIs, request validation should reject invalid page/size values per the contract rather than silently clamping every value; clamping in the service acts as a defensive safeguard. Tenant ID comes from the authenticated identity, never from a client-controlled query parameter.

### 6.2. Query Repository Accepts Criteria and Pageable

Define the repository around query intent:

~~~java
public interface BookSearchRepository {
    Page<BookSummary> search(
        BookSearchCriteria criteria,
        int page,
        int size,
        BookSortField sortBy,
        SortDirection direction
    );
}
~~~

The adapter implementation can use Spring Data JPA Specifications, Criteria API, QueryDSL, or parameterized SQL. The adapter's job is converting criteria into database predicates and selecting only the required fields.

Example of a simple Spring Data repository:

~~~java
public interface BookJpaRepository
        extends JpaRepository<BookEntity, UUID>,
                JpaSpecificationExecutor<BookEntity> {
}
~~~

The application service can construct a Specification from provided filters and call findAll(specification, pageable). For list screens needing only a few fields, consider projections instead of loading full entities.

### 6.3. Building Pageable with a Sort Allowlist

~~~java
Pageable toPageable(
    int zeroBasedPage,
    int size,
    BookSortField sortBy,
    SortDirection direction
) {
    String property = SORT_COLUMNS.get(sortBy);

    Sort.Direction springDirection =
        direction == SortDirection.ASC
            ? Sort.Direction.ASC
            : Sort.Direction.DESC;

    Sort sort = Sort.by(springDirection, property)
        .and(Sort.by(Sort.Direction.ASC, "id"));

    return PageRequest.of(zeroBasedPage, size, sort);
}
~~~

This example assumes sortBy has already been validated and exists in the allowlist. Never pass raw client sort strings straight into PageRequest. Even though Spring Data checks sort properties against entity mappings, an allowlist is still needed to restrict which fields the API exposes publicly and prevent unintended expensive queries.

## 7. Page, Slice, and Projection

Frameworks can return results along with metadata. Choose the response type according to UI needs.

| Return Type | Provided Information | Typical Cost | Best For |
|---|---|---|---|
| List | Items only | No automatic count/page metadata | Small, already-bounded sets |
| Slice | Content and whether a next page exists | Often only needs to fetch one extra row | "Load more", infinite scroll |
| Page | Content, item count, and total pages | Usually requires a count query | Tables showing page numbers/totals |
| Cursor page | Content and next cursor | Avoids deep offsets | Feeds or large datasets |

### 7.1. Page Can Trigger a Count Query

A Page typically needs the total element count to compute totalPages. Consequently, the repository may run one query for data and one count query.

~~~sql
SELECT id, title
FROM books
WHERE category = :category
ORDER BY title ASC, id ASC
LIMIT :size OFFSET :offset;

SELECT COUNT(*)
FROM books
WHERE category = :category;
~~~

With complex filters or very large tables, the count query can take substantial time. If the UI only needs to know whether a next page exists, Slice can be a better fit; the repository only fetches one extra record to determine hasNext.

### 7.2. Projections Reduce Data Volume

If a table only displays id, title, author, and publication date, there is no need to load the full entity and unused relationships. Projections reduce data read, transformation, and serialization cost.

~~~java
public record BookSummary(
    UUID id,
    String title,
    String authorName,
    LocalDate publishedAt
) {}
~~~

You can use JPQL constructor projections, interface projections, or query DTOs. If a mapper accesses lazy relationships per entity, the application can trigger N+1 queries; projections select the necessary fields right in the query.

### 7.3. Avoid Arbitrarily Combining Collection Fetch Joins with Pagination

Fetch joining a collection can multiply the SQL rows per parent entity. Combined with pagination, the database may limit over join rows rather than parent entities; some ORMs may load large datasets and paginate in memory or log warnings.

For lists, prefer projections or fetching only necessary to-one relationships. If collection data is needed, fetch the page of parent IDs first and then query related data in batches, or use a controlled batch fetching strategy.

## 8. Indexes and Query Optimization

Placing pagination/filtering/sorting in the database is only fast when queries can use indexes and read minimal data. Indexes must be driven by actual query patterns, not added blindly to every column.

### 8.1. Indexes Aligned with Predicates and Ordering

Consider a common query:

~~~sql
WHERE tenant_id = ?
  AND category = ?
ORDER BY published_at DESC, id ASC
LIMIT 20
~~~

A composite index can be considered for this pattern, for example:

~~~sql
CREATE INDEX idx_books_tenant_category_published
ON books (tenant_id, category, published_at DESC, id ASC);
~~~

This is an illustrative example for a DBMS supporting that index syntax. Whether an index is actually used depends on the database engine, data distribution, predicates, collation, and execution plan. Verify with EXPLAIN/EXPLAIN ANALYZE on realistic data.

### 8.2. Column Order in a Composite Index

Composite index design typically weighs:

- Common equality predicates such as tenant_id and category.
- Range predicates such as created_at.
- Columns serving ORDER BY.
- Predicate selectivity and frequent query patterns.

There is no single "filter columns always precede sort columns" rule for every query. Inspect query plans and workloads. Overly wide indexes increase write overhead, storage size, and maintenance cost.

### 8.3. Substring Searches May Not Use B-Trees Effectively

Conditions like LIKE '%keyword%' generally struggle to leverage standard B-tree indexes because of the leading wildcard. For substring or text search, consider full-text indexes, trigram indexes, or a dedicated search engine depending on the database and language.

If the business only needs prefix matching, LIKE 'keyword%' is often friendlier to B-tree indexes, subject to collation and data normalization.

### 8.4. Select Only Needed Columns

Avoid SELECT * on list screens when entities hold large columns such as long text, JSON, or blobs. Projections reduce I/O, memory, and serialization time.

Likewise, do not return hundreds of fields in a response just because the entity has them. The ViewModel/response contract should reflect only the information the screen needs.

## 9. Consistency When Data Changes Between Pages

Offset pagination can experience row drift. For example, a user views page 2. Before they open page 3, a new record is inserted at the top of the list. Subsequent items shift positions; the user may see a duplicate item or miss one.

Keyset pagination reduces drift caused by new inserts ahead of the cursor, though it does not eliminate all mutations. If a record's sort key changes or a record is deleted, subsequent results can still vary.

Options include:

- Use keyset pagination for continuous browsing over frequently changing datasets.
- Use an appropriate snapshot or transaction when a consistent result set is needed within a read session.
- Record a snapshot timestamp or version if the product requires paging through a fixed result set.
- Accept fresh data on each request if that is the desired experience and document it clearly.
- Use stable sort keys and a unique tie-breaker.

Avoid holding a database transaction open for minutes while a user clicks between pages. Long snapshots put pressure on the database. Choose a consistency level aligned with business needs.

## 10. URLs and Pagination Experience

For lists that can be bookmarked or shared, filter criteria, page, and sort usually belong in the query string:

~~~text
/books?keyword=java&category=programming&page=2&size=25&sortBy=PUBLISHED_AT&direction=DESC
~~~

Advantages:

- Reloading preserves active filters.
- Browser Back/Forward restores navigation state.
- Users can bookmark or share links.
- Server-rendered MVC can reconstruct the page from the query string.
- Makes testing and bug reproduction easier.

Never place secrets or sensitive personal data in URLs. Also bound query string length and filter count.

### 10.1. Preserving Filters Across Page Changes

When a user selects the next page, current filters and sort settings must be preserved. If only page changes while category and keyword are dropped, the list jumps to a different dataset.

For example, with Thymeleaf, the placeholders below represent template variables prepared from the ViewModel:

~~~html
<a th:href="@{/books(page=NEXT_PAGE, size=PAGE_SIZE, keyword=KEYWORD, category=CATEGORY)}">Next</a>
~~~

Production templates must handle hasNext being false, preserve empty filter states cleanly, and generate appropriate previous/next links.

### 10.2. Resetting the Page When Filters Change

If a user is on page 8 and changes category, the new result set might have only 2 pages. When filters change, the UI should reset page back to the first page. Otherwise, the server may return an empty page even though the new result set has data.

Similarly, changing sort order causes records to shift positions. Reset the cursor or page whenever query criteria change.

### 10.3. Accessibility

- Use a labeled nav landmark, e.g., "Pagination".
- Mark the current page with aria-current="page".
- Give previous/next controls clear accessible names and proper disabled state when unavailable.
- Display total count or result range if provided by the API.
- Do not rely solely on color to indicate the current page.
- After switching pages via client-side navigation, update the heading or announce via a live region so screen reader users know content changed.

## 11. Security and Query Limits

Filters and sorting are also a security surface. List endpoints must enforce authorization before returning results.

### 11.1. Tenant and Access Rights Must Be Server-Determined

Never trust tenantId, ownerId, or role sent by the client. The application service obtains access scope from the authenticated user and injects predicates into the query.

Example:

~~~sql
SELECT id, title
FROM books
WHERE tenant_id = :current_tenant
  AND category = :category
ORDER BY title ASC, id ASC
LIMIT :size OFFSET :offset;
~~~

If an endpoint lets admins view another tenant, check that permission explicitly and audit it. Never let an arbitrary tenant filter become an authorization bypass.

### 11.2. Sort and Filter Need Allowlists

Expose only product-approved sort and filter fields. Never allow clients to query internal columns, sensitive data, or expensive relationships.

Use enums/allowlists for:

- Sort field names.
- Sort directions ASC/DESC.
- Filter enums.
- Operators such as equals, contains, before, after.
- Searchable fields.

Filter values use query parameter binding; identifiers/sort columns are mapped from an allowed list.

### 11.3. Bounding Request Cost

A list endpoint can be abused with oversized page sizes, huge keywords, excessive filters, or sorting on unindexed columns. Enforce:

- Maximum page size.
- Keyword length limits.
- Maximum number of values in list-based filters.
- Reasonable query timeouts.
- Per-user/tenant rate limiting when needed.
- Sorting/filtering allowed only on evaluated fields.
- Monitoring for slow queries and returned row counts.

## 12. Caching List Results

List results can be cached if data fits and a clear invalidation strategy exists. Cache keys must include every factor affecting the output:

- Tenant or authorization scope.
- Keywords and filters.
- Page/size or cursor.
- Sort field and direction.
- Locale if content is localized.
- Data version or cache policy.

Never share a cache key across two tenants if results differ by permissions. Never store private responses in a public cache. For frequently changing data, short TTLs or event-driven invalidation may be more appropriate.

Caching cannot fix a broken query or missing index. First ensure the query is correct and measure performance; only then consider caching.

## 13. Common Design Mistakes

| Symptom | Consequence | Improvement |
|---|---|---|
| Loading all data and slicing pages in the Controller | Wastes memory and time | Move limit/offset or cursor into the query |
| Filtering after fetching a page | Missing results and wrong total count | Apply WHERE predicates before pagination |
| Sorting in the View after receiving one page | Only sorts items within that page | Sort the full result set in the query layer |
| Concatenating sortBy directly into SQL | Injection risk and internal column exposure | Use an enum/allowlist |
| Missing tie-breaker | Unstable order across pages | Add a unique key to ORDER BY |
| Unbounded page size | Requests can cause heavy load | Enforce default and maximum |
| Running count query even when UI does not need totals | Extra database cost | Use Slice or cursor where appropriate |
| Deep offsets on large tables | Database must skip many rows | Consider keyset pagination |
| Fetch joining collections with pagination | Row multiplication, wrong paging, or excessive loads | Projections, batching, or two-step queries |
| Dropping filters from URLs/links | Page navigation loses criteria | Preserve query string and reset page when filters change |
| Not taking tenant from server context | Risks leaking another tenant's data | Add authorization scope in query service |
| Creating indexes by guesswork | Wastes storage and write overhead without helping queries | Measure with execution plans |
| Cache keys omitting filters or tenant | Wrong results or data leaks | Include every factor affecting access and output |
| Failing to test concurrent data mutations | Duplicate or skipped records | Define consistency model and test cursor/offset |

## 14. Testing Pagination, Filtering, and Sorting

Testing must verify more than "the response has 20 items." Verify dataset accuracy, ordering, metadata, and authorization boundaries.

### 14.1. Pagination Tests

- First page contains up to the maximum items.
- Last page returns the remaining items.
- Out-of-range page returns empty results or error per contract.
- Zero, negative, or oversized size values are handled properly.
- One-based/zero-based page indices translate consistently.
- Pages do not repeat records on static data.
- Tie-breakers enforce stable ordering when sort keys tie.

### 14.2. Filter Tests

- Each individual filter works accurately.
- Multiple combined filters apply AND/OR logic per contract.
- Empty filters are ignored or handled per policy.
- Date ranges handle start and end boundaries accurately.
- Keywords containing %, _, diacritics, and special characters work safely.
- Invalid filters return clear errors.
- Tenant scope is always enforced.

### 14.3. Sort Tests

- Each allowlisted sort field works properly.
- ASC and DESC produce corresponding orders.
- Tied sort keys preserve deterministic order via tie-breaker.
- Unsupported sort fields are rejected or default per contract.
- Clients cannot query internal columns or inject SQL expressions via sort.

### 14.4. Performance and Integration Tests

- Check emitted query count and detect N+1.
- Inspect execution plans on sufficiently large datasets.
- Measure count query time separately from data query time.
- Compare deep offset vs. keyset if applicable to the use case.
- Verify responses return only needed projections.
- Verify cache keys never mix tenants/filters.
- Verify behavior when records are inserted/deleted between page transitions.

Do not hardcode arbitrary millisecond thresholds without considering environment and dataset size. Measure with realistic data, track percentiles, and inspect query plans rather than relying on a single run on a dev laptop.

## 15. Checklist for Placing Pagination, Filtering, and Sorting at the Right Layer

- [ ] View only submits criteria and renders results.
- [ ] Controller handles binding, validation, and HTTP request conversion.
- [ ] Application service enforces defaults, maximums, tenant scope, and authorization.
- [ ] Query repository executes filtering, sorting, and pagination in the database.
- [ ] Filters are applied before page limiting.
- [ ] Sort fields and directions are allowlisted.
- [ ] Ordering includes a unique tie-breaker.
- [ ] Offset vs. keyset is chosen based on user navigation and data scale.
- [ ] Total count is computed only when the UI genuinely requires it.
- [ ] Projections are used to avoid loading unnecessary entities/relationships.
- [ ] Indexes and execution plans are checked against real query patterns.
- [ ] URLs preserve filter/sort/page when bookmarking and Back/Forward are needed.
- [ ] Changing filters or sort resets page/cursor appropriately.
- [ ] Cache keys include authorization scope and all criteria affecting output.
- [ ] Tests cover boundary cases, access control, sorting, cursors, and concurrent mutations.

Pagination, filtering, and sorting are part of an end-to-end query contract across MVC. The View expresses what the user wants to see; the Controller turns the request into structured data; the application service enforces scope and limits; the repository builds safe queries; and the database performs the work over the full dataset. When responsibilities sit at the right layer, the application avoids unnecessary data loading, keeps results consistent, and scales cleanly as lists grow.
