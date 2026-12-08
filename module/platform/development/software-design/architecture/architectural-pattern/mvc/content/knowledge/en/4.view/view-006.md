# Displaying Lists, Details, and Empty States

## 1. The Role of View in MVC

In the Model–View–Controller architecture, the **View** is responsible for presenting information so users can observe and interact with it. In web applications, the View is typically HTML generated from server-side templates or UI rendered in the browser. The View receives data prepared by the Controller and organizes it into headings, tables, links, status labels, forms, and messages.

In a book management feature, users typically need three fundamental views:

- **List:** browse multiple books, search, filter, sort, and open an item.
- **Detail:** inspect full details of a single book and permitted actions.
- **Empty state:** understand why the list currently has no items and know what next step can be taken.

These three views are connected. The list provides links to details; details provide a way back to the list; the empty state prevents users from mistaking a valid zero-item result for a data-loading error.

The View should stay focused on presentation. Rules such as whether a user is allowed to edit a book, which books appear in search results, or whether a book exists must be decided in the business and request-handling layers. The Controller translates those outcomes into data suited for the View.

## 2. Data Flow from Controller to View

For a list page, a typical flow is:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant C as BookController
    participant S as BookService
    participant R as BookRepository
    participant V as View Template
    U->>B: Open /books?q=java
    B->>C: GET /books?q=java
    C->>S: Search books by criteria
    S->>R: Query list and pagination
    R-->>S: Query results
    S-->>C: Data and page info
    C->>V: Pass View Model
    V-->>B: List HTML or empty state
~~~

The Controller should not pass full persistence objects into templates if the View only needs a few fields. Instead, the Controller or presentation layer can convert business results into a **View Model**: a data structure dedicated to display purposes.

For example, an item in the book list may only need:

~~~java
public record BookListItem(
        UUID id,
        String title,
        String authorName,
        String isbn,
        String statusLabel
) {}

public record PageInfo(
        int currentPage,
        int totalPages,
        long totalItems
) {}
~~~

`BookListItem` does not need every relationship of the `Book` Entity, internal metadata, or non-public data. `PageInfo` provides what the View needs to render pagination navigation. Actual type names and structures depend on the application.

## 3. Designing the List Screen

A good list page helps users quickly answer three questions: what kind of data they are viewing, which items exist, and what they can do next. Accordingly, the page usually includes a clear heading, a search/filter area, total result count when useful, list content, and navigation.

### Choosing the Right Presentation Structure

A **table** fits well when users need to compare multiple attributes across records, such as title, author, ISBN, status, and updated date. Tables require meaningful column headers, and each row needs a clear link or action.

A **list** works well when each item has few attributes or text-heavy content. **Cards** are helpful when items include descriptions, images, or distinct actions. Do not use a table simply because data comes from a database; choose the structure based on the user's task.

### List View Example with Thymeleaf

The template below illustrates a book table. `books` is the View Model list supplied by the Controller:

~~~html
<main>
  <header>
    <h1>Book List</h1>
    <a th:href="@{/books/new}">Add book</a>
  </header>

  <form method="get" th:action="@{/books}" role="search">
    <label for="book-query">Search by title or author</label>
    <input id="book-query" name="q" type="search"
           th:value="${query}" />
    <button type="submit">Search</button>
  </form>

  <table th:if="${!#lists.isEmpty(books)}">
    <caption>Library book catalog</caption>
    <thead>
      <tr>
        <th scope="col">Title</th>
        <th scope="col">Author</th>
        <th scope="col">ISBN</th>
        <th scope="col">Status</th>
      </tr>
    </thead>
    <tbody>
      <tr th:each="book : ${books}">
        <td>
          <a th:href="@{/books/{id}(id=${book.id})}"
             th:text="${book.title}">Book title</a>
        </td>
        <td th:text="${book.authorName}">Author name</td>
        <td th:text="${book.isbn}">ISBN</td>
        <td th:text="${book.statusLabel}">Available</td>
      </tr>
    </tbody>
  </table>
</main>
~~~

`th:each` loops through items; `th:text` inserts values as text using Thymeleaf's default escaping; `th:href` constructs detail URLs from IDs. Using parameterized path URLs keeps the View from manually concatenating URL strings.

This example assumes the Controller always supplies `books` as a non-null collection. Standardize this data contract: have the View receive an empty collection when there are no results rather than having to handle both `null` and collections.

### Search, Filtering, and Sorting

When lists contain lots of data, search and filtering help users narrow results. Criteria are typically expressed as query parameters, for example:

~~~http
GET /books?q=java&status=AVAILABLE&sort=title&page=0&size=20
~~~

The Controller reads parameters, checks valid bounds, and asks the Service to execute the query. The View reflects the active criteria so users understand why they see that result set. When changing pages or sorting order, active filters should be preserved.

Avoid having templates filter entire large lists on the server using conditional loops. Searching, filtering, sorting, and paginating large datasets belong in the query layer or Service. The View only presents results and navigation options.

### Pagination

Pagination limits how many records are sent in one response and helps users step through the result set. The View typically needs the current page, total pages, and active search/filter parameters.

~~~html
<nav aria-label="Page navigation" th:if="${page.totalPages > 1}">
  <a th:if="${page.currentPage > 0}"
     th:href="@{/books(q=${query}, page=${page.currentPage - 1})}">
    Previous page
  </a>
  <span>
    Page <span th:text="${page.currentPage + 1}">1</span>
    / <span th:text="${page.totalPages}">5</span>
  </span>
  <a th:if="${page.currentPage + 1 < page.totalPages}"
     th:href="@{/books(q=${query}, page=${page.currentPage + 1})}">
    Next page
  </a>
</nav>
~~~

This is a minimal example illustrating preservation of the search keyword. If the page also uses status, sort order, or page size, those parameters must be preserved when building links too. Do not display previous/next links when the user is already at the respective boundary. The Controller should handle out-of-range page/size parameters and avoid returning a misleading blank page if a user enters a non-existent page number.

## 4. Designing the Detail Screen

A detail page focuses on a single object. Users need to recognize which item they are viewing, what the key details are, what its current status is, and which actions can be taken.

On a book detail page, details might include title, author, ISBN, description, publication date, and circulation status. Arrange them by importance and group related attributes. Less critical or admin-only fields can sit in a secondary area.

### Detail View Example with Thymeleaf

~~~html
<main>
  <nav aria-label="Breadcrumb">
    <a th:href="@{/books}">Book List</a>
    <span aria-hidden="true">/</span>
    <span aria-current="page" th:text="${book.title}">Book title</span>
  </nav>

  <article>
    <header>
      <h1 th:text="${book.title}">Book title</h1>
      <p>
        Status:
        <span th:text="${book.statusLabel}">Available</span>
      </p>
    </header>

    <dl>
      <dt>Author</dt>
      <dd th:text="${book.authorName}">Author name</dd>

      <dt>ISBN</dt>
      <dd th:text="${book.isbn}">ISBN</dd>

      <dt>Publication date</dt>
      <dd th:text="${book.publishedDateLabel}">01/01/2025</dd>
    </dl>

    <section aria-labelledby="description-heading">
      <h2 id="description-heading">Description</h2>
      <p th:text="${book.description}">Book description</p>
    </section>

    <a th:href="@{/books/{id}/edit(id=${book.id})}">Edit</a>
  </article>
</main>
~~~

`<dl>`, `<dt>`, and `<dd>` express the relationship between attribute names and values. A link back to the list keeps users oriented. If users need to return to their previous filters and page, the application can preserve navigation parameters in the URL or provide an intentional return link.

Not every user is allowed to edit. The Controller or authorization layer must decide that permission; the View only receives a flag or list of permitted actions to render. Hiding the edit link does not replace permission checks on the update endpoint.

### When a Record Is Not Found

A detail request for a non-existent ID should normally be handled as resource not found, e.g., HTTP `404 Not Found`, with an appropriate message page. Do not render a detail page with blank fields, as that leads users to think the record exists without data.

Similarly, if a user lacks permission to view a resource, the application must apply a consistent access policy and return the proper status code. Not-found, unauthorized, and system-error states are distinct scenarios that need separation in the request-handling layer.

## 5. Designing Empty States

An **empty state** is how the View responds when a valid content area currently has no items to show. It is part of UI design, not a default error.

A helpful empty state generally has three parts:

1. **Context:** indicates which data area is empty.
2. **Explanation:** states the reason fitting the situation.
3. **Next action:** suggests creating a new item, clearing filters, or trying another keyword when possible.

### Distinguishing Empty Scenarios

| Scenario | Meaning | Appropriate response |
|---|---|---|
| No initial data | The system has no records yet | Explain that the list is empty and offer a create action if the user has permission |
| No search results | Data exists overall, but nothing matches the current criteria | Show active keywords/filters and suggest changing keywords or clearing filters |
| Filter returns empty | Data exists, but none belongs to the selected group | Clearly state that filters are narrowing results and allow resetting |
| Current page has no items | Pagination parameter does not correspond to a valid page | Adjust the page in the Controller or redirect the user to a valid page |
| Detail not found | ID does not represent an existing resource | Return 404 and display a not-found page |
| Failed to load data | Query or service encountered an error | Display an appropriate error message with retry guidance if suitable |

Avoid using the same “No data” message for every scenario. Users need to know whether they haven't created data yet, their search found no match, or the system encountered an error. A query failure must never be turned into an empty collection, because doing so masks errors and misleads users about data state.

### Example of Two Empty States in Thymeleaf

~~~html
<section th:if="${#lists.isEmpty(books) and !filtersApplied}"
         aria-labelledby="empty-library-heading">
  <h2 id="empty-library-heading">The library has no books yet</h2>
  <p>You can add the first book to the catalog.</p>
  <a th:if="${canCreateBook}" th:href="@{/books/new}">Add book</a>
</section>

<section th:if="${#lists.isEmpty(books) and filtersApplied}"
         aria-labelledby="no-results-heading">
  <h2 id="no-results-heading">No matching books found</h2>
  <p>Try another keyword or clear your current filters.</p>
  <a th:href="@{/books}">Clear filters</a>
</section>
~~~

`filtersApplied` is View Model data prepared by the Controller from validated search/filter criteria. `canCreateBook` reflects server-determined permissions. The View uses these values to pick appropriate content rather than inferring permissions or querying data itself.

In real applications, evaluate empty state based on total result count and current page. An empty page because the user requested page 99 does not mean the catalog itself is empty. Have the Service/Controller normalize pagination or supply a dedicated state for invalid page parameters.

## 6. Status Display and Messaging

Statuses like “Available”, “Borrowed”, and “Retired” help users recognize an item's condition. The View should display clear text labels. Color can aid recognition, but must never be the sole indicator, since users may not distinguish colors or may use screen readers.

For example, a status badge can combine text and presentation styling:

~~~html
<span class="status status--available">Available</span>
<span class="status status--borrowed">Borrowed</span>
~~~

CSS classes should be chosen from application-controlled values derived from known enums or status codes. Never insert an arbitrary user-provided string directly into `class` or `style` attributes. Labels should be translated into user-friendly phrasing at the presentation layer.

Messages should be concise, specific, and action-oriented. For example, “No books found matching ‘Advanced Java’” is more helpful than “No data”. Avoid technical messages such as table names, SQL queries, or stack traces.

## 7. Accessibility and Responsive Design

The View needs to work well with keyboards, screen readers, small screens, and different zoom levels.

**Use semantic HTML structure.** Each page should have a main `<h1>` heading, sections with hierarchical headings, tables with `<caption>`, and column headers using `<th scope="col">`. This helps assistive technologies understand content structure.

**Label controls.** Search inputs need a `<label>` linked via `for` and `id`. Buttons should have text describing the action. Links need text clear enough when read out of context, avoiding repeated vague links like “See more”.

**Do not rely on color alone.** Status labels need text; errors need clear messages linked to relevant fields in forms. Current page state can use `aria-current="page"`.

**Support keyboard and focus.** Links, buttons, and controls must be keyboard reachable; focus order must be logical, and focus indicators must not be removed without an equally visible replacement.

**Design for small screens.** Wide tables may require intentional horizontal scrolling regions or switching to a card layout at narrow widths. Do not drop attribute labels when switching layouts. Key content and primary actions must remain easy to find without zooming or scrolling in multiple directions.

If a list updates asynchronously after filtering, new results can be announced via an appropriate status region such as `aria-live="polite"`. Use live regions only when content updates dynamically; do not add extra ARIA attributes when semantic HTML already conveys complete information.

## 8. Safety When Displaying Data

Displayed data may come from users, imported files, or external systems. The View must encode output by context so content is treated as data rather than executable code.

With Thymeleaf, `th:text` is the right choice for plain text because it escapes content. Avoid `th:utext` for untrusted content; it injects unescaped HTML into the page and can create Cross-Site Scripting (XSS) vulnerabilities. If business requirements genuinely require formatted HTML content, sanitize HTML with a trusted library and restrict allowed tags/attributes.

The View should receive only data needed for presentation. Never include passwords, tokens, unrelated personal details, or internal fields in HTML, even if hidden via CSS. Data present in HTML source can still be inspected by users.

Action links and buttons only aid user experience. The server must still authenticate, check resource permissions, and validate data on every request. Users can craft URLs or send requests without clicking links in the View.

## 9. Testing the View

Tests should verify that the View accurately represents states and the data contract, not merely that a template renders without throwing an error.

| Case | What to verify |
|---|---|
| List with data | Required columns or items appear; detail links contain the right IDs |
| Initial empty list | Creation guidance appears when user has permission |
| Search with no results | Search message and filter-reset link appear |
| Filters and pagination | Active parameters are preserved across page switches |
| Valid detail | Correct data and permitted actions render |
| Non-existent detail | Returns 404 response and appropriate message page |
| Data with special characters | Text is escaped; user-provided HTML/JavaScript does not execute |
| Small-screen presentation | Main content and primary actions remain usable |

Service unit tests verify query results and business rules. Controller tests verify data placed in the model and proper HTTP statuses. Template or integration tests verify that the final HTML contains expected content, links, and states. Accessibility checks can additionally verify labels, heading hierarchy, keyboard navigation, and contrast.

## 10. Common Design Mistakes

- **Empty list with no explanation:** users do not know whether to create data or adjust filters.
- **Using empty state to hide errors:** failed queries get turned into empty lists, misleading users into thinking no data exists.
- **Exposing full Entities:** couples the View to persistence structure and risks leaking unnecessary fields.
- **Putting business logic in templates:** complex conditions in the View are hard to test and may not apply across other flows.
- **Dropping filters on pagination:** users switch pages and lose search context.
- **Using color alone to convey status:** information becomes unclear to users who cannot distinguish colors.
- **Using unescaped HTML:** input data can turn into executable code in the browser.
- **Hiding actions without enforcing permissions:** endpoints can still be invoked directly if the server skips authorization checks.

## 11. Conclusion

The list View helps users browse and locate items; the detail View helps them understand a specific item; the empty state explains valid situations where there is no content to display. These three presentations should share a clear data contract from the Controller, distinguish empty data from errors, and provide helpful navigation paths.

When designing a View in MVC, determine what data users need to see, which states can occur, which actions are permitted, and how presentation stays clear, safe, and accessible across devices. A well-designed View accurately reflects business outcomes without taking on Model or Controller responsibilities.
