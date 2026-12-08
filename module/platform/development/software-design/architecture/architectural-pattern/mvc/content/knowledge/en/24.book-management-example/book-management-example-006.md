# Paginated and Filtered List Display Flow

In a book management application, the list page is usually where users start searching and select a book to view details. As the number of books grows, returning all records in a single request slows down queries, increases memory usage, and makes the interface hard to use. Pagination limits the number of results loaded per request; filters narrow the dataset by keyword, category, or status.

This is a classic MVC flow: the Controller receives query parameters, normalizes search criteria, and invokes the use case; the Model/query service fetches a page of data from the repository; the View renders the list, empty states, and navigation links. Search parameters are placed in the URL so users can reload, bookmark, or share results.

This lesson builds this flow using Spring MVC and Thymeleaf. The focus is on request/response contracts, stable pagination, safe filtering, preserving criteria across page navigation, and testing key scenarios.

## 1. Desired Behavior of the Book List Page

Suppose the system manages the following information fields:

- Book code and title.
- Author.
- Category.
- Circulation status, such as available, borrowed, or withdrawn.
- Publication date.

Users open the list page, enter a keyword, select a category or status, and navigate through result pages. A sensible UI contract might be:

| Component | Behavior |
|---|---|
| GET /books | Display the first page with default filters |
| keyword | Search in title or author name |
| categoryId | Return only books in the selected category |
| status | Return only books with the selected status |
| page | Page number, 0-based in the internal API |
| size | Number of rows per page, with a maximum cap |
| sort | Sort field from an allowed list |
| direction | asc or desc |
| Result | Book list, total result count, and navigation metadata |

Example URL:

~~~text
/books?keyword=clean&categoryId=3&status=AVAILABLE&page=0&size=20&sort=title&direction=asc
~~~

GET is appropriate for searching and filtering because the operation only reads data. The URL represents the search state so it can be bookmarked, refreshed, or shared. Do not put secrets such as access tokens, passwords, or sensitive personal data into the query string.

## 2. Request Flow Through MVC

A list request can pass through the following steps:

1. The browser sends GET with query parameters.
2. Spring MVC maps the request to BookController.
3. The Controller reads and normalizes filters, page, size, and sort direction.
4. The application service calls the repository port to search data.
5. The persistence adapter constructs a filtered and paginated database query.
6. The page result is converted into presentation data.
7. The Controller puts the list, filters, and pagination metadata into Spring's Model.
8. Thymeleaf renders HTML containing the form, book table, empty state, and page links.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as BookController
    participant S as BookSearchService
    participant R as BookRepository
    participant DB as Database
    participant V as Thymeleaf View
    U->>C: GET /books?keyword=clean&page=0
    C->>C: Normalize query parameters
    C->>S: BookSearchCriteria
    S->>R: search(criteria)
    R->>DB: Query + ORDER BY + LIMIT/OFFSET
    DB-->>R: One page of results and total count
    R-->>S: BookPage
    S-->>C: BookPage
    C->>V: Model + books/list
    V-->>U: List HTML and navigation
~~~

The Controller should not load all books and then filter in memory. The database needs to execute WHERE, ORDER BY, and row limits so the application receives only the data needed for the current page.

## 3. Designing Query Parameters and Default Rules

A filter should have explicit defaults and be normalized before building a query:

| Parameter | Default | Rules |
|---|---|---|
| keyword | null | trim whitespace, empty string to null, length limit |
| categoryId | null | accept only valid IDs; check permission/scope if needed |
| status | null | accept only published enum values |
| page | 0 | disallow negative values |
| size | 20 | minimum 1, maximum 100 or an appropriate cap |
| sort | title | map through an allowlist |
| direction | asc | accept only asc or desc |

Capping page size prevents a request from asking for hundreds of thousands of records. If a client sends size=100000, the server should clamp it to the cap or return a validation error per the contract. Do not use arbitrary raw values as-is.

When the user changes filters, reset to the first page. For instance, if the user is on page=4 and changes category, the new result may have only one page; keeping page=4 would show an empty page even though matching books exist.

Distinguish internal page numbers from displayed page numbers:

- Spring Data typically uses 0-based page indices.
- UIs typically display the first page as 1.
- When generating navigation URLs, use the 0-based index.
- When displaying to users, add 1.

## 4. Request Model for Filters

Query parameters can be grouped into a form object for binding. Simple example:

~~~java
public class BookListFilter {
    @Size(max = 100)
    private String keyword;

    @Positive
    private Long categoryId;
    private BookStatus status;

    private Integer page = 0;

    private Integer size = 20;

    private String sort = "title";
    private String direction = "asc";

    // Getters and setters
}
~~~

This is the web adapter's request model. It describes what users can submit, not the Book domain entity. If a value fails to bind, such as a status not in the enum, Spring may produce a binding error; the Controller must handle it per contract instead of letting an unexpected exception surface.

Another option is declaring individual parameters with @RequestParam. This is clear for endpoints with few fields; a form object is convenient when the filter has many fields and the current state must be passed back to the View.

### 4.1. Normalizing Data Before Searching

Do not pass all values directly from the request into Pageable or queries. Create a normalized criteria object:

~~~java
public enum BookSort {
    TITLE,
    AUTHOR,
    PUBLISHED_AT
}

public enum SortDirection {
    ASC,
    DESC
}

public record BookSearchCriteria(
        String keyword,
        Long categoryId,
        BookStatus status,
        int page,
        int size,
        BookSort sort,
        SortDirection direction
) {
    public static BookSearchCriteria from(BookListFilter filter) {
        String keyword = filter.getKeyword();
        if (keyword != null) {
            keyword = keyword.trim();
            if (keyword.isEmpty()) {
                keyword = null;
            }
        }

        int page = Math.max(0,
                filter.getPage() == null ? 0 : filter.getPage());
        int requestedSize = filter.getSize() == null
                ? 20 : filter.getSize();
        int size = Math.max(1, Math.min(requestedSize, 100));

        BookSort sort = switch (filter.getSort() == null
                ? "" : filter.getSort().toLowerCase(Locale.ROOT)) {
            case "author" -> BookSort.AUTHOR;
            case "publishedat" -> BookSort.PUBLISHED_AT;
            default -> BookSort.TITLE;
        };

        SortDirection direction =
                "desc".equalsIgnoreCase(filter.getDirection())
                        ? SortDirection.DESC
                        : SortDirection.ASC;

        return new BookSearchCriteria(
                keyword,
                filter.getCategoryId(),
                filter.getStatus(),
                page,
                size,
                sort,
                direction
        );
    }
}
~~~

The snippet illustrates a normalization policy. In a real project, clearly decide whether to return errors for invalid parameters or fall back to defaults. Do not silently truncate or alter data in confusing ways when the user expects an error message.

If using Bean Validation, place BindingResult right next to the validated parameter. If using a clamping policy, check for nulls and bounds before building Pageable to avoid runtime errors. For categoryId, verify that the category exists and falls within the scope the user is permitted to view.

In this example, keywords longer than 100 characters and invalid categoryIds are rejected by Bean Validation; negative pages are clamped to 0 and size is bounded between 1 and 100. The Controller returns an error page when binding/validation fails. This keeps invalid-input handling consistent with the illustrative code.

## 5. Allowlist for Sort Fields

Sorting is part of the query contract, yet column or property names cannot be bound like ordinary SQL values. Never concatenate client-supplied sort strings directly into SQL queries.

Unsafe example:

~~~java
String sql = "select * from books order by " + requestSort;
~~~

If requestSort is concatenated directly into SQL, users can inject unexpected expressions into the query. Even with an ORM, do not let clients pick arbitrary properties because that can expose internal fields or trigger expensive queries.

Map public names to allowed properties:

~~~java
private Sort toSpringSort(BookSearchCriteria criteria) {
    String property = switch (criteria.sort()) {
        case TITLE -> "title";
        case AUTHOR -> "author.name";
        case PUBLISHED_AT -> "publishedAt";
    };

    Sort.Direction direction =
            criteria.direction() == SortDirection.DESC
                    ? Sort.Direction.DESC
                    : Sort.Direction.ASC;

    return Sort.by(direction, property)
            .and(Sort.by(Sort.Direction.ASC, "id"));
}
~~~

Adding ID as a secondary criterion establishes a deterministic order when multiple books share the same title, author, or publication date. Without a tie-breaker, records with equal sort values can shift positions between requests, causing duplicates or skipped rows during pagination.

An allowlist also lets the API use friendly names like publishedAt while the entity/database uses another name. Never return internal property names or SQL statements to clients.

## 6. Database-Level Pagination

Pagination should be executed inside the query. With Spring Data JPA, Pageable holds the page index, page size, and sort; the repository can return Page to provide the current list along with the total element count.

Repository example:

~~~java
public interface BookJpaRepository
        extends JpaRepository<BookEntity, Long> {

    @Query(
        value = """
            select new com.example.library.book.BookListItem(
                b.id, b.title, a.name, c.name, b.status, b.publishedAt
            )
            from BookEntity b
            join b.author a
            left join b.category c
            where (
                :keyword is null
                or lower(b.title) like lower(concat('%', :keyword, '%'))
                or lower(a.name) like lower(concat('%', :keyword, '%'))
            )
            and (:categoryId is null or c.id = :categoryId)
            and (:status is null or b.status = :status)
            """,
        countQuery = """
            select count(b)
            from BookEntity b
            join b.author a
            left join b.category c
            where (
                :keyword is null
                or lower(b.title) like lower(concat('%', :keyword, '%'))
                or lower(a.name) like lower(concat('%', :keyword, '%'))
            )
            and (:categoryId is null or c.id = :categoryId)
            and (:status is null or b.status = :status)
            """
    )
    Page<BookListItem> search(
            @Param("keyword") String keyword,
            @Param("categoryId") Long categoryId,
            @Param("status") BookStatus status,
            Pageable pageable
    );
}
~~~

BookListItem is a projection containing only the data needed for each row in the list:

~~~java
public record BookListItem(
        Long id,
        String title,
        String authorName,
        String categoryName,
        BookStatus status,
        LocalDate publishedAt
) {
}
~~~

JPQL constructor projections require the constructor/record signature to match the order and types in the select clause. Package names in the example are illustrative; replace them with your actual packages. If the author or category relationship can be absent, adjust the join and types accordingly.

### 6.1. Why Is a Count Query Needed?

Page usually needs the total result count to calculate total pages and display "Showing 1–20 of 235 books". Spring Data can generate count queries automatically, but for queries with joins or complex projections, declaring countQuery explicitly helps control cost and correctness.

If the UI only needs a "Next" button and does not need the total page count, consider Slice. Slice only needs to know whether a next page exists and can avoid a separate COUNT query.

### 6.2. Do Not Load Full Entities When Only a List Is Needed

The list page typically does not need long descriptions, binary images, loan history, or all Book relationships. Projections reduce the amount of data transferred from the database and avoid loading unnecessary relationships.

If using entities and the template accesses lazy author or category associations, N+1 queries can occur. Inspect actual SQL, use projections, appropriate fetch joins, or entity graphs for required data.

## 7. Repository Port and Paginated Result

In a simple application, the application service can use Spring Data's Page directly. If you want to keep the application layer independent of Spring, define a dedicated page result type and let the persistence adapter convert it.

Independent result type:

~~~java
public record BookPage(
        List<BookListItem> items,
        int page,
        int size,
        long totalItems,
        int totalPages
) {
    public boolean hasPrevious() {
        return totalPages > 0 && page > 0 && page < totalPages;
    }

    public boolean hasNext() {
        return totalPages > 0 && page < totalPages - 1;
    }
}
~~~

Repository port:

~~~java
public interface BookSearchRepository {
    BookPage search(BookSearchCriteria criteria);
}
~~~

The persistence adapter converts criteria to Pageable and Page:

~~~java
@Repository
public class JpaBookSearchAdapter implements BookSearchRepository {
    private final BookJpaRepository books;

    public JpaBookSearchAdapter(BookJpaRepository books) {
        this.books = books;
    }

    @Override
    public BookPage search(BookSearchCriteria criteria) {
        Pageable pageable = PageRequest.of(
                criteria.page(),
                criteria.size(),
                toSpringSort(criteria)
        );

        Page<BookListItem> result = books.search(
                criteria.keyword(),
                criteria.categoryId(),
                criteria.status(),
                pageable
        );

        return new BookPage(
                result.getContent(),
                result.getNumber(),
                result.getSize(),
                result.getTotalElements(),
                result.getTotalPages()
        );
    }

    private Sort toSpringSort(BookSearchCriteria criteria) {
        String property = switch (criteria.sort()) {
            case TITLE -> "title";
            case AUTHOR -> "author.name";
            case PUBLISHED_AT -> "publishedAt";
        };
        Sort.Direction direction =
                criteria.direction() == SortDirection.DESC
                        ? Sort.Direction.DESC
                        : Sort.Direction.ASC;
        return Sort.by(direction, property)
                .and(Sort.by(Sort.Direction.ASC, "id"));
    }
}
~~~

The application service retains the orchestration role:

~~~java
@Service
public class BookSearchService {
    private final BookSearchRepository repository;

    public BookSearchService(BookSearchRepository repository) {
        this.repository = repository;
    }

    public BookPage search(BookSearchCriteria criteria) {
        return repository.search(criteria);
    }
}
~~~

This structure has more layers than the bare minimum. For a small application, Spring Data's Page can be used directly in the service. Separating a port and BookPage is helpful when you want to test application logic independently of the framework or support multiple persistence adapters.

## 8. Controller Coordinating the List Page

The Controller receives filters, constructs search criteria, invokes the service, and prepares data for the View:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final BookSearchService searchBooks;
    private final CategoryQueryService categories;

    public BookController(
            BookSearchService searchBooks,
            CategoryQueryService categories
    ) {
        this.searchBooks = searchBooks;
        this.categories = categories;
    }

    @GetMapping
    public String list(
            @Valid @ModelAttribute BookListFilter filter,
            BindingResult bindingResult,
            Model model
    ) {
        if (bindingResult.hasErrors()) {
            model.addAttribute("categories", categories.listVisible());
            return "books/invalid-filter";
        }

        BookSearchCriteria criteria = BookSearchCriteria.from(filter);
        BookPage result = searchBooks.search(criteria);

        model.addAttribute("books", result);
        model.addAttribute("filter", BookFilterView.from(criteria));
        model.addAttribute("categories", categories.listVisible());
        model.addAttribute(
                "currentPageNumber",
                result.totalPages() == 0 ? 0 : result.page() + 1
        );
        model.addAttribute(
                "pageOutOfRange",
                result.totalPages() > 0 && result.page() >= result.totalPages()
        );
        model.addAttribute(
                "sort",
                criteria.sort().name().toLowerCase(Locale.ROOT)
        );
        model.addAttribute(
                "direction",
                criteria.direction().name().toLowerCase(Locale.ROOT)
        );

        return "books/list";
    }
}
~~~

The ViewModel retains normalized values so the form displays the exact current search state:

~~~java
public record BookFilterView(
        String keyword,
        Long categoryId,
        BookStatus status,
        int page,
        int size,
        String sort,
        String direction
) {
    public static BookFilterView from(BookSearchCriteria criteria) {
        return new BookFilterView(
                criteria.keyword(),
                criteria.categoryId(),
                criteria.status(),
                criteria.page(),
                criteria.size(),
                criteria.sort().name().toLowerCase(Locale.ROOT),
                criteria.direction().name().toLowerCase(Locale.ROOT)
        );
    }
}
~~~

The Controller in the example checks BindingResult before running the search; the books/invalid-filter View presents binding/validation errors along with the entered form. If the category list depends on tenant or permissions, CategoryQueryService must return only the scope the user is permitted to view. Do not let the Controller fetch categories via a direct database query.

### 8.1. When Page Exceeds the Last Page

If the user sends a very large page number, the query may return an empty list even when matching results exist for the filter. There are several policies:

- Return an empty page while preserving the page index.
- Redirect to the last valid page.
- Redirect to the first page with a notice.
- Return a validation error if page is out of bounds.

Pick one consistent policy. For typical search pages, returning an empty page or redirecting to the last page is usually clear; avoid silently displaying another page's data while the URL still shows the old page number.

In the Controller example, pageOutOfRange allows the View to display a message and a link back to the first page. If the product wants to automatically redirect to the last page, perform a redirect preserving all filters/sorts and replacing page with the valid index.

## 9. View: Filter Form, Results Table, and Navigation

The View needs to present both the current data and the search state. A basic GET form:

~~~html
<form method="get" action="/books">
  <label for="keyword">Keyword</label>
  <input id="keyword" name="keyword" type="search" />

  <label for="categoryId">Category</label>
  <select id="categoryId" name="categoryId">
    <option value="">All categories</option>
    <!-- Options rendered from category list -->
  </select>

  <label for="status">Status</label>
  <select id="status" name="status">
    <option value="">All statuses</option>
    <option value="AVAILABLE">Available</option>
    <option value="BORROWED">Borrowed</option>
    <option value="WITHDRAWN">Withdrawn</option>
  </select>

  <button type="submit">Filter books</button>
  <a href="/books">Clear filters</a>
</form>
~~~

This is an illustrative HTML structure. In Thymeleaf, use form binding or dynamic attributes to preserve the current values of keyword, category, and status across page loads. The clear filters link navigates back to the base URL, resetting page and search criteria to defaults.

### 9.1. List Table

A table typically displays:

| Code | Title | Author | Category | Status | Publication Date |
|---|---|---|---|---|---|
| BK-001 | Clean Code | Robert C. Martin | Programming | Available | 2008-08-01 |
| BK-002 | Refactoring | Martin Fowler | Programming | Borrowed | 2018-11-19 |

The values above are illustrative sample data. The View should use data prepared in BookListItem or the ViewModel; do not call repositories from templates.

If there is a view-details action, links should use the book's ID. Edit/delete buttons should appear only per provided capabilities or permissions, while the corresponding endpoints must still check authorization on the server.

### 9.2. Pagination Information

Users need to know:

- Current page.
- Number of results on the page.
- Total number of results if provided by the system.
- Whether a previous or next page exists.

Display example:

~~~text
Showing 21–40 of 235 books
Page 2 / 12
< Previous     1     2     3     ...     12     Next >
~~~

If the total result count is 0, do not display "Page 1 / 0". Display a message indicating no matching books were found and preserve filters so the user can adjust them easily.

### 9.3. Preserving Filters When Navigating Pages

A pagination link must preserve keyword, categoryId, status, size, sort, and direction. Only page changes.

Example URL for the next page:

~~~text
/books?keyword=clean&categoryId=3&status=AVAILABLE&page=1&size=20&sort=title&direction=asc
~~~

When the user changes sort or filter, reset page to 0. Failing to preserve criteria makes users lose their search context when clicking "Next".

In Thymeleaf, URLs can be built using link expressions with the current query parameters. Verify that URLs are properly encoded, especially when keyword contains spaces, Vietnamese diacritics, `&`, `+`, or special characters.

## 10. Empty States, Errors, and Large Datasets

The list page needs to distinguish different states:

| State | View Content |
|---|---|
| Results found | Display table and navigation |
| No books in the system | Notice that no books exist yet, optionally with an add-book button |
| No results matching filter | Notice suggesting trying another keyword or criteria |
| Invalid parameters | Understandable error message and entered values if safe |
| Service/database error | Error page or error response per contract |
| Unauthorized user | 403 or 404 per policy |

Do not show the exact same "No books found" message for both an empty catalog and an unmatched filter if users need different next actions.

For large datasets, avoid rendering thousands of page numbers. Display previous/next buttons, a small window around the current page, and first/last pages. Ensure disabled buttons have clear states and remain keyboard-accessible.

## 11. Performance of Filtering and Pagination Queries

Pagination reduces the amount of data sent to the application, but it does not automatically make every query fast. Performance depends on filters, sorting, joins, indexes, and page depth.

### 11.1. Indexing Frequently Used Criteria

If users frequently filter by categoryId and status and then sort by title, examine the query plan and add appropriate indexes. Composite indexes must match the order and selectivity of actual predicates; do not create indexes for every parameter combination.

Contains searches with a leading wildcard such as %clean% typically cannot use standard B-tree indexes efficiently. For large datasets, consider:

- Prefix search if UX allows.
- Database full-text search.
- Trigrams or search indexes supported by the DBMS.
- A dedicated search engine when genuinely needed.

### 11.2. Offset Pagination vs. Keyset Pagination

PageRequest normally uses offset/limit. This is easy to understand and supports jumping to arbitrary pages, but queries at very deep offsets can be expensive because the database must scan through many rows before returning results.

Keyset pagination (seek pagination) uses values from the last record of the previous page as a cursor, such as title and id:

~~~sql
select id, title, author_name
from book_list
where (title, id) > (:lastTitle, :lastId)
order by title asc, id asc
limit :pageSize
~~~

This is illustrative syntax; tuple comparison support depends on the database. It can be replaced by the equivalent predicate:

~~~sql
where title > :lastTitle
   or (title = :lastTitle and id > :lastId)
~~~

Keyset pagination suits very large lists, infinite scrolling, and workflows that do not need arbitrary page jumps. It requires a deterministic order, properly encoded/validated cursors, and defined behavior when data changes between loads.

### 11.3. Total Record Count and Count Queries

Count queries can be costly for filters with multiple joins or large tables. If UX does not need total pages, use Slice or cursors merely to know whether more data exists. If exact totals are needed, measure count query cost and optimize according to the query plan.

Do not cache total counts without accounting for filter criteria, tenant, and update timing. Cache keys must include every factor affecting the result, and authorization must still be checked per request.

## 12. Security in Search and Pagination

Even a read-only page has risks that must be controlled:

- **SQL injection:** use parameter binding for keyword, categoryId, and status; do not concatenate request strings into SQL.
- **LIKE wildcards:** if literal matching is desired, escape `%` and `_` characters in keyword using the database's ESCAPE syntax; parameter binding does not automatically turn wildcards into literal characters.
- **Sort injection:** allow only predefined sort fields.
- **IDOR/tenant leakage:** filter data by tenant or user scope on the server.
- **Sensitive data:** do not put tokens or private information into URLs.
- **Output encoding:** render titles/author names as data rather than interpreting them as arbitrary HTML.
- **Resource exhaustion:** cap size, keyword length, and query complexity.
- **Authorization:** check permission to view books or categories on the server side.

In multi-tenant systems, tenantId must be taken from the authenticated context and included in query criteria. Never rely on a client-supplied tenantId to determine data scope.

When some data is off-limits to the user, enforce the policy in the query/service or repository adapter by design. Do not load all records and merely hide certain rows in the View.

## 13. Testing the List Flow

Tests must cover filters, pagination, sorting, and access permissions.

### 13.1. MVC Slice Test

Example testing a GET request with filter and page:

~~~java
@WebMvcTest(BookController.class)
class BookControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    BookSearchService searchBooks;

    @MockitoBean
    CategoryQueryService categories;

    @Test
    void listDisplaysFilteredPage() throws Exception {
        given(searchBooks.search(any()))
                .willReturn(new BookPage(
                        List.of(bookListItem(1L, "Clean Code")),
                        1,
                        20,
                        21,
                        2
                ));
        given(categories.listVisible()).willReturn(List.of());

        mockMvc.perform(get("/books")
                        .param("keyword", "clean")
                        .param("page", "1")
                        .param("size", "20")
                        .param("sort", "title")
                        .param("direction", "asc"))
                .andExpect(status().isOk())
                .andExpect(view().name("books/list"))
                .andExpect(model().attributeExists("books", "filter"))
                .andExpect(model().attribute(
                        "currentPageNumber",
                        2
                ));
    }
}
~~~

Fixtures like bookListItem must be defined in the test. The MockitoBean annotation exists in newer Spring Framework versions; in older versions, use the corresponding mock bean mechanism. If the Controller requires a principal or security setup, configure test authentication to match the application.

### 13.2. Testing Criteria Normalization

Unit tests for BookSearchCriteria should verify:

- Keyword is trimmed and blank strings become null.
- Negative page falls back to 0 or is rejected per policy.
- Oversized page size is clamped or fails validation.
- Invalid sort falls back to default or is rejected.
- Direction accepts only asc/desc.
- Category/status filters are preserved when navigating pages.

### 13.3. Repository Integration Tests

Use a test database to verify:

- Keyword matches title and author according to rules.
- Category and status combine with AND per contract.
- Sorting has a stable ID tie-breaker.
- First page and next page have no overlapping records when data is unchanged.
- Count query returns the accurate total.
- No data outside the permitted tenant/scope is returned.

Do not mock the repository and conclude the JPQL query is correct. Queries, joins, counts, and sorting must be tested against an appropriate database.

### 13.4. Testing UI and Navigation

Browser tests can verify:

- The form retains filter values after submission.
- Next page links preserve keyword, category, status, and sort.
- Changing filters resets page back to the beginning.
- Empty states render accurately.
- Previous/next buttons have appropriate states.
- Users can operate via keyboard with meaningful labels.

You do not need to snapshot the entire HTML if you only need to verify these behaviors. Use locators by role, label, and accessible name.

## 14. End-to-End Data Flow Example

Suppose a user searches for books with keyword "clean", in the programming category, currently available, sorted ascending by title, and views the second page.

Request:

~~~text
GET /books?keyword=clean&categoryId=3&status=AVAILABLE&page=1&size=20&sort=title&direction=asc
~~~

The Controller converts the request into normalized criteria:

~~~text
keyword = "clean"
categoryId = 3
status = AVAILABLE
page = 1
size = 20
sort = TITLE
direction = ASC
~~~

The repository applies filter conditions, deterministic sorting, and fetches 20 rows:

~~~sql
select ...
from books
where title or author matches 'clean'
  and category_id = 3
  and status = 'AVAILABLE'
order by title asc, id asc
limit 20 offset 20
~~~

The View receives:

- List of 20 books for the current page.
- Total results and total pages.
- Active filters.
- Current sort and direction.
- hasPrevious and hasNext flags.

When the user clicks the next page, the new URL replaces page with 2 while keeping all other criteria intact. When changing category, page resets to 0.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Loading all books and filtering in Java | Wastes memory and time | Filter/paginate at the database |
| Not capping page size | Requests can demand huge amounts of data | Clamp or validate size |
| Sorting by raw client-supplied string | Injection risk and unexpected queries | Allowlist sort fields |
| Missing tie-breaker | Unstable ordering across pages | Add ID or unique key |
| Changing filter while keeping old page | Results can be unexpectedly empty | Reset page to 0 |
| Pagination links dropping filters | Users lose search context | Preserve all query parameters |
| Templates accessing lazy relations | N+1 queries | Use projections or controlled fetching |
| Using Page when UX needs no total count | Costly count queries | Consider Slice/cursor |
| Not handling out-of-range pages | Confusing empty pages | Choose a consistent policy |
| Using JPA entity as ViewModel | Exposes internal fields, lazy loading, coupling | Use appropriate projections/DTOs |
| Only hiding rows in the View | Data can leak via direct requests | Filter permissions on the server |
| Caching without all filters/tenant | Serves wrong results | Include full context in cache key and check permissions |

## 16. List Page Review Checklist

Before finalizing a paginated and filtered list page, verify:

- Does the GET URL represent filter state and support bookmarking?
- Are defaults for page, size, sort, and direction clear?
- Is keyword trimmed and length-limited?
- Does page size have a maximum cap?
- Does the sort field have an allowlist and stable tie-breaker?
- Is filtering executed at the database?
- Does the projection fetch only fields needed for the list?
- Is the count query actually necessary?
- Do previous/next links preserve all filters and sorting?
- Does page reset to 0 when filters change?
- Do empty catalogs, unmatched filters, and parameter errors have appropriate messages?
- Does the query enforce tenant and authorization on the server?
- Is user data escaped when rendered?
- Are Controller, criteria, repository, and navigation tested?
- Have query plans and N+1 behavior been checked with sufficient data?

## 17. Conclusion

A paginated and filtered list page is a clear example of how MVC coordinates in a book management application. The Controller receives query parameters and orchestrates the use case; the Model/query service normalizes criteria, queries the repository, and returns a page of results; and the View renders the list, current filters, and navigation.

A solid flow filters and paginates at the database, bounds request sizes, uses an allowlist for sorting, maintains deterministic ordering, and preserves search criteria in the URL. Combined with permission checks, empty states, error handling, and boundary-specific testing, the list page stays user-friendly and scales as the catalog grows.
