# Requirements for Listing, Viewing Details, Creating, and Editing Book Information

A book management application is a suitable example for practicing Model–View–Controller (MVC): users browse the catalog, view details of a book, create a new record, and update existing data. These operations appear simple, yet they still require clearly defining data, access permissions, validation, error responses, and the boundaries between the Controller, business logic, persistence, and the View.

This lesson translates those four needs into an implementable and testable functional specification. The example uses a Spring MVC web application with HTML and Thymeleaf. The principles regarding requests, use cases, data, and responses also apply to REST APIs or other MVC frameworks.

The illustrated scope is bibliographic catalog management. Library circulation workflows such as borrowing/returning, physical copy management, overdue fines, reservations, and warehouse allocation are outside these four use cases. If the product requires those capabilities, they should be modeled as separate use cases and concepts.

## 1. Context and Goals

A library or bookstore needs to maintain a catalog so staff can look up and update information. The catalog may contain hundreds or thousands of titles. Users need to quickly find a book by title, author, or ISBN; staff need to add new books and correct information when inaccurate data is discovered.

The system needs to support four capabilities:

1. **Book list:** view existing books, search, filter, and paginate.
2. **Book details:** view full information for a selected book.
3. **Create book:** enter information and save a new book title.
4. **Edit book:** open a form pre-populated with current data, modify it, and save the changes.

~~~mermaid
flowchart TD
    L[Book list] -->|Select a book| D[Book details]
    L -->|Add book| N[Create form]
    D -->|Edit information| E[Edit form]
    N -->|Valid data| S[Book saved]
    E -->|Valid data| S
    S --> D
    N -->|Invalid data| N
    E -->|Invalid data| E
~~~

The design goal is for each request to be received by the Controller, the application service to execute the use case, the repository to access data, and the View to present the result. Do not let templates query the database directly or let the Controller hold all business rules.

## 2. Actors, Permissions, and Business Assumptions

To keep requirements unambiguous, we need to define who uses each feature. This example uses two actor groups:

| Actor | View list/details | Create book | Edit book |
|---|---:|---:|---:|
| Catalog viewer | Yes | No | No |
| Book management staff | Yes | Yes | Yes |

The application may require login for all pages or allow guests to view the public catalog. In this lesson, we assume the catalog is readable; create and edit operations are restricted to users with the `BOOK_CATALOG_WRITE` authority.

Some data assumptions:

- Each book title has a unique internal identifier.
- ISBN is a book identifier and must be normalized before checking for duplicates.
- Title is a required field.
- A book has at least one author; a simple system may store author names as text.
- Publisher, publication date, category, and description may be optional.
- Editing information does not alter borrowing/return history or physical copy counts.

These assumptions should be confirmed with the product owner before production implementation. For example, a book with multiple editions may require separate Book and Edition models; in that case, the ISBN typically belongs to the edition rather than the general work.

## 3. Functional Requirement: Book List

The user opens the list page and receives the books currently managed. Each row or book card should display enough information for quick recognition:

- Title.
- Author.
- ISBN if present.
- Publisher or publication year if present.
- Link to the detail page.

The list needs to support:

- Searching by title, author, or ISBN.
- Filtering by category if the data has categorization.
- Sorting by title, author, publication date, or last updated timestamp.
- Pagination so the entire catalog is not loaded in a single request.
- Displaying an empty state when no books match.

Acceptance criteria:

1. When opening GET /books, the system displays the list in the agreed default order.
2. When entering a keyword, the results include only books matching the search criteria.
3. When there are no results, the page displays an appropriate message and still allows clearing filters.
4. When navigating between pages, the current keyword and filters are preserved.
5. Each book has a link that opens the correct detail page.

## 4. Functional Requirement: View Book Details

The user selects a book from the list or opens the detail URL directly. The detail page displays the stored fields:

- Internal code or ISBN.
- Title.
- Author.
- Publisher.
- Publication date or year.
- Category.
- Description.
- Creation and update timestamps if needed for management staff.

Acceptance criteria:

1. If the ID is valid and exists, the correct book information is displayed.
2. If the ID does not exist, return a 404 page or 404 response depending on the client type.
3. Users with edit permission see the edit action; read-only users do not see this action.
4. Hiding the edit button is only for UI presentation; the server must still check permissions when receiving an update request.

## 5. Functional Requirement: Create a New Book

Authorized staff open the create book form, enter information, and submit a save request.

| Field | Required | Rules |
|---|---:|---|
| ISBN | Per catalog policy | Valid format; unique after normalization |
| Title | Yes | Non-blank; length limit |
| Author | Yes | At least one author name |
| Publisher | No | Length limit |
| Publication date | No | Valid date, not in the future if policy requires |
| Category | No | Must belong to the allowed category catalog |
| Description | No | Length limit; safely rendered |

Acceptance criteria:

1. Unauthorized users are rejected when opening or submitting the create book form.
2. A valid form creates exactly one new record.
3. A duplicate ISBN is rejected with a clear message.
4. Invalid data is re-displayed along with field-level errors; valid entered data is preserved.
5. Upon successful creation, the application redirects to the detail or list page and displays a success notice.
6. Refreshing the page after the redirect does not re-submit the POST request just executed.

## 6. Functional Requirement: Edit Book Information

Staff open the edit page from the book details. The form is pre-filled with the current data. After making changes, the user submits the form to update.

Acceptance criteria:

1. The edit form can only be opened when the book exists and the actor has permission.
2. Current fields are pre-filled into the form.
3. Valid data updates the exact book without creating a new record.
4. The ISBN may remain unchanged; if changed, it must be checked for duplicates against other books.
5. If the data is invalid, the form is re-rendered with error messages.
6. If the book was deleted or no longer exists before the update, the application returns 404.
7. If someone else updated the same record beforehand, the application handles the conflict according to policy rather than silently overwriting.

## 7. Non-Functional Requirements

| Category | Illustrative Requirement |
|---|---|
| Performance | List uses pagination; search queries are bounded |
| Security | Only authorized actors can create/edit; use CSRF protection for session-based forms |
| Data integrity | ISBN is unique in the database; required data is validated |
| Usability | Errors are attached to fields; form preserves entered data |
| Maintainability | Thin Controller; use cases can be tested independently |
| Observability | Error logs include request ID; do not log full sensitive form data |
| Accessibility | Forms have labels, error messages associated with fields, and keyboard navigation |

Concrete numbers such as response time, page size, and length limits must be determined based on product and infrastructure requirements, rather than arbitrarily picking a value and treating it as a universal standard.

## 8. Book Data Model

A simple model can be represented as follows:

~~~mermaid
erDiagram
    BOOK {
        UUID id PK
        VARCHAR isbn UK
        VARCHAR title
        VARCHAR author
        VARCHAR publisher
        DATE publication_date
        VARCHAR category
        TEXT description
        TIMESTAMP created_at
        TIMESTAMP updated_at
        BIGINT version
    }
~~~

id is the internal key. isbn has a unique constraint after normalization. version supports optimistic locking if the application needs to detect concurrent updates.

Condensed entity example:

~~~java
@Entity
@Table(
        name = "books",
        uniqueConstraints = @UniqueConstraint(
                name = "uk_books_isbn",
                columnNames = "isbn"
        )
)
public class Book {
    @Id
    @GeneratedValue
    private UUID id;

    @Column(length = 17)
    private String isbn;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, length = 300)
    private String author;

    @Column(length = 160)
    private String publisher;

    private LocalDate publicationDate;

    @Column(length = 80)
    private String category;

    @Column(length = 4000)
    private String description;

    @Version
    private long version;

    protected Book() {
    }

    // Factory and business behavior are placed in the domain model.
}
~~~

This is a model for an example with a single text author name. If multiple authors are needed, authors are managed as separate entities, or multiple languages must be supported, replace it with an appropriate relationship and data types. Do not try to stretch a text column into a relational model by storing delimited strings.

### 8.1. ISBN Normalization

Users may enter an ISBN with hyphens or spaces. Before saving and checking for duplicates, the application should normalize the format according to the chosen rule, such as stripping separators and uppercasing the letter X in ISBN-10.

Simply checking that a string has 10 or 13 characters is not enough to confirm a valid ISBN; ISBN-10 and ISBN-13 have specific checksum rules. A dedicated validator or a proven library can be used.

If ISBN is an optional field, whitespace-only values should be normalized to null before saving instead of storing an empty string. How databases handle multiple null values in a unique constraint can vary; clarify the policy according to the DBMS in use.

Do not check for duplicates solely in the application service. A database unique constraint is the final line of defense against two concurrent requests creating the same ISBN.

## 9. Data Contracts Between Form, Application, and View

Do not use a single Book entity for every role. Separating data types helps restrict input and output fields.

~~~java
public record BookForm(
        @NotBlank @Size(max = 200) String title,
        @Size(max = 17) String isbn,
        @NotBlank @Size(max = 300) String author,
        @Size(max = 160) String publisher,
        @PastOrPresent LocalDate publicationDate,
        @Size(max = 80) String category,
        @Size(max = 4000) String description,
        Long version
) {
    public static BookForm empty() {
        return new BookForm("", "", "", "", null, "", "", null);
    }
}
~~~

In a real project, the ISBN validator and publication date rules must match business policy. PastOrPresent is only an example if the library does not accept future publication dates; if the system manages upcoming books, this rule needs to change.

Application command:

~~~java
public record CreateBookCommand(
        String title,
        String isbn,
        String author,
        String publisher,
        LocalDate publicationDate,
        String category,
        String description
) {}

public record UpdateBookCommand(
        String title,
        String isbn,
        String author,
        String publisher,
        LocalDate publicationDate,
        String category,
        String description,
        Long expectedVersion
) {}
~~~

View DTO:

~~~java
public record BookListItem(
        UUID id,
        String title,
        String author,
        String isbn,
        String publisher
) {}

public record BookDetailView(
        UUID id,
        String title,
        String author,
        String isbn,
        String publisher,
        LocalDate publicationDate,
        String category,
        String description,
        Instant updatedAt,
        Long version
) {}
~~~

The Form DTO represents data the user is allowed to submit; the command expresses the business intent; the View DTO contains only the data needed for presentation. These three types may share some fields, but they should not be assumed identical by default.

## 10. Mapping the Four Use Cases to Endpoints

For HTML MVC, the following routes can be used:

| Use case | Method | URL | Result |
|---|---|---|---|
| List | GET | /books | Render books/list |
| Details | GET | /books/{id} | Render books/detail |
| Create form | GET | /books/new | Render books/form |
| Save new book | POST | /books | Validate, create, redirect |
| Edit form | GET | /books/{id}/edit | Render books/form |
| Save update | POST | /books/{id} | Validate, update, redirect |

For a REST API, you can use GET /api/books, GET /api/books/{id}, POST /api/books, and PUT /api/books/{id}. The API can return status 201 Created with a Location header on successful creation, and 200 OK or 204 No Content on update according to the chosen contract.

Do not arbitrarily mix HTML routes and API routes just because they use the same application service. The web adapter and REST adapter can share use cases while maintaining separate HTTP contracts.

## 11. Overall Processing Flow in MVC

When staff create a book:

~~~mermaid
sequenceDiagram
    actor Staff as Staff
    participant B as Browser
    participant C as BookController
    participant A as BookCommandService
    participant D as Book Domain
    participant R as BookRepository
    participant DB as Database

    Staff->>B: Fill book form
    B->>C: POST /books + form data + CSRF
    C->>C: Bind and validate
    C->>A: create(CreateBookCommand)
    A->>R: Check ISBN
    R->>DB: Query ISBN
    DB-->>R: Not found
    A->>D: Create Book
    A->>R: save(Book)
    R->>DB: INSERT
    DB-->>R: Book ID
    R-->>A: Book
    A-->>C: Book ID
    C-->>B: Redirect /books/{id}
    B->>C: GET /books/{id}
    C-->>B: Book details HTML
~~~

The actual flow may include additional security filters, exception handlers, transaction interceptors, and a ViewResolver. The diagram focuses on the primary responsibility of each layer.

## 12. Suggested Package Structure

~~~text
com.example.library/
├── book/
│   ├── web/
│   │   ├── BookController.java
│   │   ├── BookForm.java
│   │   └── BookViewMapper.java
│   ├── application/
│   │   ├── BookQueryService.java
│   │   ├── BookCommandService.java
│   │   ├── CreateBookCommand.java
│   │   └── UpdateBookCommand.java
│   ├── domain/
│   │   ├── Book.java
│   │   └── Isbn.java
│   └── infrastructure/
│       ├── JpaBookRepository.java
│       └── SpringDataBookRepository.java
├── shared/
│   └── web/
│       └── GlobalExceptionHandler.java
└── LibraryApplication.java
~~~

This is a suggested structure. Small projects can use fewer packages; large projects can add more ports, adapters, and module boundaries. The important thing is that the Controller does not depend directly on ORM details and the domain does not depend on Spring MVC.

## 13. Repository for List and Details

The repository can provide the following operations:

~~~java
public interface BookRepository {
    Page<BookListItem> search(
            String keyword,
            String category,
            Pageable pageable
    );

    Optional<Book> findById(UUID id);

    boolean existsByNormalizedIsbn(String isbn);

    boolean existsByNormalizedIsbnAndIdNot(String isbn, UUID id);

    Book save(Book book);
}
~~~

This is an illustrative application-facing port. The implementation can use Spring Data JPA and projections so that full entities are not loaded when only list data is needed.

For lists, paginate at the database. Do not load all books and filter in Java when the catalog can grow large. For search queries, agree on rules for case sensitivity, Vietnamese diacritics, and whitespace handling. Search behavior depends on the database/collation and may require a full-text index if data volume is large.

## 14. Application Service for Queries

The query service is responsible for fetching appropriate data for the list and detail views:

~~~java
@Service
public class BookQueryService {
    private final BookRepository bookRepository;

    public BookQueryService(BookRepository bookRepository) {
        this.bookRepository = bookRepository;
    }

    @Transactional(readOnly = true)
    public Page<BookListItem> search(
            String keyword,
            String category,
            Pageable pageable
    ) {
        return bookRepository.search(
                normalizeKeyword(keyword),
                category,
                pageable
        );
    }

    @Transactional(readOnly = true)
    public BookDetailView getDetail(UUID id) {
        Book book = bookRepository.findById(id)
                .orElseThrow(BookNotFoundException::new);
        return BookViewMapper.toDetail(book);
    }
}
~~~

normalizeKeyword can trim whitespace and normalize the string according to search policy. Do not strip Vietnamese diacritics automatically if the product requires accent sensitivity; this decision must align with how the database searches.

The query service returns DTOs instead of entities so that the Controller and View do not depend on the persistence structure.

## 15. Application Service for Creating and Updating

The command service orchestrates operations that modify data:

~~~java
@Service
public class BookCommandService {
    private final BookRepository bookRepository;

    public BookCommandService(BookRepository bookRepository) {
        this.bookRepository = bookRepository;
    }

    @Transactional
    public UUID create(CreateBookCommand command) {
        String isbn = normalizeIsbn(command.isbn());
        ensureIsbnAvailable(isbn, null);

        Book book = Book.create(
                isbn,
                command.title().trim(),
                command.author().trim(),
                command.publisher(),
                command.publicationDate(),
                command.category(),
                command.description()
        );
        return bookRepository.save(book).getId();
    }

    @Transactional
    public void update(UUID id, UpdateBookCommand command) {
        Book book = bookRepository.findById(id)
                .orElseThrow(BookNotFoundException::new);

        if (command.expectedVersion() == null
                || book.getVersion() != command.expectedVersion()) {
            throw new BookVersionConflictException();
        }

        String isbn = normalizeIsbn(command.isbn());
        ensureIsbnAvailable(isbn, id);

        book.updateInformation(
                isbn,
                command.title().trim(),
                command.author().trim(),
                command.publisher(),
                command.publicationDate(),
                command.category(),
                command.description()
        );
        bookRepository.save(book);
    }

    private void ensureIsbnAvailable(String isbn, UUID currentId) {
        if (isbn == null || isbn.isBlank()) {
            return;
        }

        boolean duplicate = currentId == null
                ? bookRepository.existsByNormalizedIsbn(isbn)
                : bookRepository.existsByNormalizedIsbnAndIdNot(isbn, currentId);

        if (duplicate) {
            throw new DuplicateIsbnException();
        }
    }
}
~~~

The code snippet illustrates the orchestration flow. In a real project, ISBN normalization can be encapsulated in a value object; validators need to check the checksum; and the database unique constraint remains the final line of defense against two concurrent requests creating the same ISBN. The application service needs to catch and map constraint errors appropriately instead of returning a stack trace.

The domain object should protect its own rules:

~~~java
public void updateInformation(
        String isbn,
        String title,
        String author,
        String publisher,
        LocalDate publicationDate,
        String category,
        String description
) {
    if (title == null || title.isBlank()) {
        throw new InvalidBookTitleException();
    }
    this.isbn = isbn;
    this.title = title;
    this.author = author;
    this.publisher = publisher;
    this.publicationDate = publicationDate;
    this.category = category;
    this.description = description;
}
~~~

Validation annotations on the form improve input UX; the domain still protects invariants when the use case is invoked from another adapter.

## 16. Controller for List, Details, and Forms

The HTML Controller can handle read use cases and form rendering:

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final BookQueryService queryService;
    private final BookCommandService commandService;

    public BookController(
            BookQueryService queryService,
            BookCommandService commandService
    ) {
        this.queryService = queryService;
        this.commandService = commandService;
    }

    @GetMapping
    public String list(
            @RequestParam(required = false) String q,
            @RequestParam(required = false) String category,
            @PageableDefault(size = 20, sort = "title") Pageable pageable,
            Model model
    ) {
        model.addAttribute("page", queryService.search(q, category, pageable));
        model.addAttribute("keyword", q);
        model.addAttribute("category", category);
        return "books/list";
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable UUID id, Model model) {
        model.addAttribute("book", queryService.getDetail(id));
        return "books/detail";
    }

    @GetMapping("/new")
    @PreAuthorize("hasAuthority('BOOK_CATALOG_WRITE')")
    public String newForm(Model model) {
        model.addAttribute("form", BookForm.empty());
        model.addAttribute("bookId", null);
        return "books/form";
    }

    @GetMapping("/{id}/edit")
    @PreAuthorize("hasAuthority('BOOK_CATALOG_WRITE')")
    public String editForm(@PathVariable UUID id, Model model) {
        BookDetailView book = queryService.getDetail(id);
        model.addAttribute("book", book);
        model.addAttribute("form", BookMapper.toForm(book));
        model.addAttribute("bookId", id);
        return "books/form";
    }
}
~~~

You must restrict the sort properties a client is allowed to request; do not pass arbitrary sort values directly from the query string down to the database. An allowlist such as title, author, and updatedAt can be defined.

## 17. Controller for Create and Edit

The two write operations can be implemented as follows:

~~~java
@PostMapping
@PreAuthorize("hasAuthority('BOOK_CATALOG_WRITE')")
public String create(
        @Valid @ModelAttribute("form") BookForm form,
        BindingResult errors,
        Model model,
        RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        model.addAttribute("bookId", null);
        return "books/form";
    }

    UUID id = commandService.create(BookMapper.toCreateCommand(form));
    redirect.addFlashAttribute("notice", "Book created.");
    return "redirect:/books/" + id;
}

@PostMapping("/{id}")
@PreAuthorize("hasAuthority('BOOK_CATALOG_WRITE')")
public String update(
        @PathVariable UUID id,
        @Valid @ModelAttribute("form") BookForm form,
        BindingResult errors,
        Model model,
        RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        model.addAttribute("bookId", id);
        return "books/form";
    }

    commandService.update(id, BookMapper.toUpdateCommand(form));
    redirect.addFlashAttribute("notice", "Book information updated.");
    return "redirect:/books/" + id;
}
~~~

When validation fails on the edit form, the Controller must re-supply all auxiliary data that the template needs, such as bookId and the category list. You can design a form view model containing both the ID and input data to avoid missing model attributes.

In Spring Security, method authorization needs to be enabled, for example via @EnableMethodSecurity, and properly configured. CSRF protection for session-based forms must still be preserved. Having annotations on the Controller does not replace record-level authorization checks if the application scopes data by branch or tenant.

## 18. Designing List and Detail Views

The books/list.html template receives page, keyword, and category from the Controller:

~~~html
<h1>Book Catalog</h1>
<form method="get" th:action="@{/books}">
    <label for="q">Search books</label>
    <input id="q" name="q" type="search" th:value="${keyword}">
    <label for="category">Category</label>
    <input id="category" name="category" th:value="${category}">
    <button type="submit">Search</button>
    <a th:href="@{/books}">Clear filters</a>
</form>

<p th:if="${page.empty}">No matching books found.</p>
<table th:if="${!page.empty}">
    <thead>
        <tr><th>Title</th><th>Author</th><th>ISBN</th></tr>
    </thead>
    <tbody>
        <tr th:each="book : ${page.content}">
            <td>
                <a th:href="@{/books/{id}(id=${book.id})}"
                   th:text="${book.title}">Book Title</a>
            </td>
            <td th:text="${book.author}">Author</td>
            <td th:text="${book.isbn}">ISBN</td>
        </tr>
    </tbody>
</table>
~~~

th:text escapes content using Thymeleaf's mechanism. Avoid using th:utext for user-supplied data without a reliable sanitization process. Descriptions or book titles may contain HTML-like strings; by default, they should be displayed as plain text.

Pagination needs to preserve the current filters. Spring Data uses 0-based page indices; the UI can display 1-based page numbers, but query parameters must use the corresponding index.

The books/detail.html template only displays the DTO prepared by the query service:

~~~html
<article>
    <h1 th:text="${book.title}">Book Title</h1>
    <dl>
        <dt>Author</dt><dd th:text="${book.author}">Author</dd>
        <dt>ISBN</dt><dd th:text="${book.isbn}">ISBN</dd>
        <dt>Publisher</dt><dd th:text="${book.publisher}">Publisher</dd>
        <dt>Publication date</dt><dd th:text="${book.publicationDate}">Date</dd>
        <dt>Category</dt><dd th:text="${book.category}">Category</dd>
    </dl>
    <p th:text="${book.description}">Book description</p>
    <a th:href="@{/books}">Back to list</a>
    <a th:if="${canEdit}"
       th:href="@{/books/{id}/edit(id=${book.id})}">Edit information</a>
</article>
~~~

canEdit only controls button visibility based on current permissions. The security filter or method authorization must still check permissions on the create and update routes.

## 19. Sharing a Form for Create and Edit

The two screens have nearly identical fields, so the books/form.html template can be shared. The Controller provides form and bookId; bookId has a value when editing and is null when creating.

~~~html
<h1 th:text="${bookId == null ? 'Add Book' : 'Edit Book Information'}">
    Add Book
</h1>

<form method="post"
      th:object="${form}"
      th:action="${bookId == null ? '/books' : '/books/' + bookId}">
    <label for="title">Title</label>
    <input id="title" type="text" th:field="*{title}">
    <p th:if="${#fields.hasErrors('title')}" th:errors="*{title}">Title error</p>

    <label for="isbn">ISBN</label>
    <input id="isbn" type="text" th:field="*{isbn}">
    <p th:if="${#fields.hasErrors('isbn')}" th:errors="*{isbn}">ISBN error</p>

    <label for="author">Author</label>
    <input id="author" type="text" th:field="*{author}">
    <p th:if="${#fields.hasErrors('author')}" th:errors="*{author}">Author error</p>

    <label for="publisher">Publisher</label>
    <input id="publisher" type="text" th:field="*{publisher}">
    <label for="publicationDate">Publication date</label>
    <input id="publicationDate" type="date" th:field="*{publicationDate}">
    <label for="category">Category</label>
    <input id="category" type="text" th:field="*{category}">
    <label for="description">Description</label>
    <textarea id="description" th:field="*{description}"></textarea>
    <input type="hidden" th:field="*{version}">
    <button type="submit">Save</button>
</form>
~~~

Thymeleaf and Spring Security integration can automatically add a hidden CSRF input when properly configured. Otherwise, the CSRF token must be added according to framework requirements. Do not disable CSRF just to make POST forms work during development.

When validation fails on the edit form, the Controller must re-supply bookId and any auxiliary data the template needs. Forms need clear labels, error messages linked to fields, and visible focus states.

## 20. Multi-Layer Validation

Validation is not just an annotation on a form. It is helpful to distinguish:

| Layer | Example | Purpose |
|---|---|---|
| Form/Request DTO | Non-blank title, length limit | Early feedback on input errors |
| Application | Actor has permission, ISBN not belonging to another book | Protect the use case |
| Domain | Valid title, update rules | Protect invariants |
| Database | NOT NULL, UNIQUE, foreign key | Protect integrity against race conditions |

An ISBN may not be duplicated at query time, yet two concurrent requests can still pass the check together. The database unique constraint prevents two records from being saved together. The application service needs to catch the constraint error appropriately and turn it into a displayable business error instead of returning a stack trace.

For categories, do not simply accept arbitrary strings if the system has a standard catalog. Use a category ID or slug and verify that the category exists, is active, and is allowed to be selected.

## 21. Error Handling and Status Codes

| Scenario | HTML MVC | REST API |
|---|---|---|
| Book not found | 404 page | 404 Not Found |
| Invalid form | Re-render form with errors | 400 Bad Request |
| Duplicate ISBN | Render form with ISBN error | 409 Conflict or 400 per contract |
| Unauthenticated | Redirect to login | 401 Unauthorized |
| Authenticated but lacking permission | 403 or 404 per policy | 403 or 404 |
| Version conflict on update | Conflict notification page | 409 Conflict |
| Unexpected system error | Generic error page with support code | 500 with safe error response |

Do not expose exception messages, SQL, or stack traces to users. Internal logs can record technical details with a request ID, but data that should not be persisted must be scrubbed.

A global exception handler can convert application errors into an error View or API response. HTML requests must be distinguished from JSON requests so that an HTML page is not returned to an API client.

## 22. Securing Book Management Operations

Read and write operations may have different policies. Assuming a publicly readable catalog:

- GET /books and GET /books/{id} are permitted for reading.
- GET /books/new and GET /books/{id}/edit require write permission.
- POST /books and POST /books/{id} require write permission.

Points to check:

- Permissions are verified on the server, not by relying on hidden buttons.
- POST forms use a CSRF token when the application uses cookie/session authentication.
- Do not bind directly to entities that have internal fields.
- Do not accept createdBy, updatedBy, role, or permissions from forms.
- Descriptions are escaped when rendered.
- Book cover file uploads, if added later, need restrictions on MIME type, size, and storage location.
- Logs do not record full form data if it contains personal data or internal information.

If users can edit books by branch or tenant, record-level permission checks are needed rather than checking only the general BOOK_CATALOG_WRITE authority.

## 23. Handling Two Staff Members Editing the Same Book

Suppose staff member A opens the edit form. Meanwhile, staff member B updates the same book. If A submits the stale form after B, the system could overwrite B's changes if there is no conflict detection mechanism.

One approach is optimistic locking with @Version. When opening the form, the View Model passes the current version into the form; when submitting an update, the command carries expectedVersion. The application service compares the version the user read with the current version:

~~~java
@Version
private long version;
~~~

The form or command carries the version that was read. On save, the ORM checks the current version. If the record has changed, the update fails with an optimistic locking exception.

Comparing expectedVersion in the use case detects when a staff member opens an old form and submits it after someone else has already updated the record. The ORM's @Version continues to protect the window between when the service reads the entity and when the write transaction commits, preventing a concurrent update from slipping in after the comparison step.

The application can:

- Return a page notifying that the data has been updated by someone else.
- Require reloading the latest data before continuing to edit.
- Display a diff so staff can decide how to merge if the business requires it.

Do not silently overwrite newer changes. For a simple catalog with few concurrent editors, optimistic locking is usually lighter than holding pessimistic locks for the entire time a user keeps a form open.

## 24. Testing the Four Use Cases

Each responsibility and some integration flows should be tested.

### 24.1. Domain Unit Tests

- Creating a book with a valid title succeeds.
- Rejecting a blank title.
- Updating information does not change the ID.
- Normalizing ISBN according to rules.
- Verifying ISBN-10/ISBN-13 checksums.

### 24.2. Repository Tests

- Searching by title, author, and ISBN.
- Filtering by category.
- Pagination and stable sorting.
- Unique ISBN constraint is enforced by the database.
- Detail query returns the correct book.

### 24.3. Application Service Tests

- Creating a book when the ISBN does not exist yet.
- Rejecting duplicate ISBNs.
- Updating an existing book.
- Reporting not found when the ID does not exist.
- Not saving when business validation fails.
- Handling update conflicts according to policy.

### 24.4. MVC Tests with MockMvc

~~~java
@WebMvcTest(BookController.class)
class BookControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    BookQueryService queryService;

    @Test
    void detailRendersBookView() throws Exception {
        UUID id = UUID.randomUUID();
        given(queryService.getDetail(id))
                .willReturn(new BookDetailView(
                        id,
                        "Clean Code",
                        "Robert C. Martin",
                        "9780132350884",
                        "Prentice Hall",
                        LocalDate.of(2008, 8, 1),
                        "Software",
                        "A book about clean code.",
                        Instant.parse("2026-01-01T00:00:00Z"),
                        0L
                ));

        mockMvc.perform(get("/books/{id}", id))
                .andExpect(status().isOk())
                .andExpect(view().name("books/detail"))
                .andExpect(model().attributeExists("book"));
    }
}
~~~

This test verifies the route, View name, and model attribute. It does not test database queries or actual template rendering; those behaviors require tests at their respective scopes.

### 24.5. Testing Validation and Permissions

Scenarios to include:

- POST creating a book with a blank title returns the form and errors.
- Valid POST creating a book invokes the use case with the right command.
- Unauthorized users cannot create or edit even when sending requests directly.
- GET with a non-existent ID returns 404.
- Duplicate ISBN is mapped to an appropriate error.
- POST request missing a CSRF token is rejected when CSRF is enabled.
- Two updates with the same version produce a conflict instead of silently overwriting.

## 25. Requirements-to-Implementation Matrix

| Requirement | Controller | Application/Domain | Repository | View |
|---|---|---|---|---|
| Display list | Receive query and pagination | Normalize search criteria | Search and paginate | Table, filters, pagination |
| View details | Receive ID, select View | Fetch and map details | Find by ID | Display information |
| Create book | Bind, validate, call use case, redirect | Check rules and create book | Check/save unique ISBN | Form and errors |
| Edit book | Receive ID, bind form, redirect | Check permissions/state, update | Read and save record | Pre-filled form |

This table is a key checkpoint during code review. If the Controller is computing business rules directly, the View is querying a repository, or the Repository is deciding user messages, responsibilities have been misplaced.

## 26. Implementation Roadmap

Implementation can proceed in the following order:

1. Confirm actors, permissions, and book data scope.
2. Define schema and rules for ISBN, title, and author.
3. Create the domain model and repository contract.
4. Create the query service for list and details.
5. Create the command service for create and update.
6. Create form DTO, validation, and mapper.
7. Create the Controller for the four use cases.
8. Create Views for list, details, and the shared form.
9. Configure security, CSRF, and exception mapping.
10. Write unit, repository, application, and MVC tests.
11. Verify pagination, search, update conflicts, and UI accessibility.

It is best to complete a small vertical slice first, such as list and details, before expanding to create/edit. This helps verify routing, persistence, and the template engine early.

## 27. Common Design Mistakes

### Putting All Business Logic in the Controller

The Controller becomes long, hard to reuse, and hard to test independently. Move use case orchestration to the application service and rules to the domain model.

### Using an Entity as the Form Binding Object

Clients can submit extra internal fields that the form was not intended to allow editing. Use a separate BookForm and map only accepted fields.

### Using One DTO for Form, Database, and Response

The three boundaries serve different purposes. Separate the form DTO, command/result, and View DTO to avoid leaking fields or coupling to persistence.

### Loading the Entire List and Paginating in Memory

Cost grows with catalog size. Use filtering and pagination at the database.

### Checking Duplicate ISBN Only via Query Before Insert

Two concurrent requests can still pass the query simultaneously. A database unique constraint is the final safeguard.

### Letting the View Load Data Directly

Templates can trigger unexpected queries and couple to persistence. Prepare the View Model in the query service.

### Hiding the Edit Button and Treating It as Security

Users can call the URL directly. The server must check authority and record-level permissions.

### Not Handling Concurrent Updates

Staff can overwrite each other's changes. Use versioning or an appropriate conflict policy.

### Losing Auxiliary Data on Failed Forms

When re-rendering the form, the Controller needs to re-supply required model attributes such as category list, ID, and display data.

## 28. Acceptance Checklist for the Book Management Application

- [ ] List displays books in the default order.
- [ ] Search, filtering, and pagination are supported.
- [ ] Empty state is clearly presented.
- [ ] Each row links to the correct book's details.
- [ ] Detail page displays the agreed fields.
- [ ] Non-existent ID returns 404.
- [ ] Create form has validation and field-level error messages.
- [ ] Successful creation saves exactly one record and redirects via PRG.
- [ ] ISBN is normalized and has a unique constraint.
- [ ] Edit form is pre-filled with current data.
- [ ] Update does not create a new record and does not silently overwrite a newer version.
- [ ] Only authorized actors can create/edit on the server side.
- [ ] CSRF is enabled for session/cookie forms.
- [ ] Views render dynamic data using safe escaping.
- [ ] Controller contains no business rules or direct persistence queries.
- [ ] Views do not access repositories.
- [ ] Appropriate unit, repository, application, and MVC tests exist.

## Conclusion

The four requirements of listing, viewing details, creating, and editing book information form a complete basic MVC example. The Controller handles requests, binding, and validation; the application service executes use cases; the domain model protects rules; the repository stores and queries data; and the View presents prepared DTOs. By clearly defining actors, data, routes, acceptance criteria, errors, and access permissions before writing code, the team can implement each flow consistently. Separating form DTOs, commands/results, and View DTOs—combined with pagination, unique constraints, CSRF, optimistic locking, and layer-by-layer testing—ensures this small example reflects the key design decisions of a real-world MVC application.
