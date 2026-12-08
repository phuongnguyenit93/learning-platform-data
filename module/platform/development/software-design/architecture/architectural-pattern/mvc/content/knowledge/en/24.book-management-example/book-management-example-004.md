# Designing the Controller and Actions

In the book management example of the **MODEL_VIEW_CONTROLLER** module, the Controller is the entry point that receives user interactions and dispatches them to the appropriate application features. A well-designed Controller keeps the request-to-result flow readable, testable, and maintainable: receive data, validate at the protocol boundary, invoke a use case, and choose a View or response. The Controller should not become the place that holds all book management rules, database queries, and UI rendering logic.

This lesson belongs to the **Book Management Example** chapter. We will design common actions such as listing, searching, viewing details, creating, editing, deleting, and changing book status. Through this, the lesson clarifies route design, Controller method organization, form binding and validation, post-write redirects, error handling, security, authorization, concurrent update control, and testing MVC flows with Java Spring MVC.

## 1. The Book Management Problem

Suppose the application manages a library with the following features:

- View the book list with pagination.
- Search by title, ISBN, author, or category.
- View detailed information for a book.
- Create a new book.
- Edit book information.
- Delete or archive a book.
- Mark a book as published or discontinued.
- Manage borrowing availability status.

Each feature begins from an interaction, but not all interactions carry the same weight. Viewing a list is a read operation; creating and editing are state-changing operations; deleting or changing status may require higher privileges and specific business rules.

The Controller coordinates these actions. It receives HTTP requests, converts data into appropriate types, invokes the application service or use case, and returns a View, redirect, or response. Rules such as whether ISBNs may be duplicated, whether a currently borrowed book can be deleted, or which users may edit books must be enforced in the application/domain layer and server-side security layers.

### 1.1. Overall Flow

~~~mermaid
flowchart TD
    U["User"] --> V["View: list / form / details"]
    V -->|"HTTP request"| C["BookController"]
    C --> B["Binding and validation"]
    B --> A["Application service / use case"]
    A --> D["Domain rules"]
    A --> R["Repository"]
    R --> DB[("Database")]
    DB --> R
    R --> A
    A --> C
    C -->|"ViewModel or redirect"| V
~~~

The diagram shows the typical flow of a server-rendered MVC application. The Controller is the web adapter. The application service orchestrates actions; the domain model protects rules; the repository handles data access; and the View simply presents the supplied results.

## 2. Defining Responsibilities Before Writing the Controller

A Controller typically handles the following tasks:

1. Receive requests and route/query/form parameters.
2. Bind HTTP data into request objects.
3. Perform input-level validation.
4. Invoke the appropriate use case or application service.
5. Transform the result into data for the View or response.
6. Select the appropriate page, redirect, or HTTP status.
7. Translate web-boundary errors into understandable responses.

A Controller should not:

- Write SQL or interact with EntityManager directly.
- Contain lengthy business rules such as deciding publication status.
- Enforce permissions merely by hiding buttons in the UI.
- Accept a JPA entity directly as form input.
- Return persistence entities as uncontrolled JSON.
- Redefine the same business rule across multiple endpoints.
- Hold per-request business state in Controller fields across requests.

Spring Controllers are typically singleton beans. Do not store per-request data in mutable Controller fields because multiple requests can execute concurrently.

### 2.1. Distinguishing Action, Endpoint, and Use Case

These three concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Endpoint/route | Address and HTTP method receiving requests | GET /books/42 |
| Controller action | Method receiving the request and coordinating | BookController.detail(...) |
| Use case | Application action with business meaning | GetBookDetails, UpdateBook |

One use case can be invoked from multiple adapters such as an MVC Controller, a REST Controller, or a message consumer. A Controller action is the piece that translates the HTTP protocol into a use case call.

## 3. Designing Routes for Book Management Actions

Routes should express resources and actions consistently. For a web application using HTML forms, the following table can be used:

| HTTP method | Route | Controller action | Purpose |
|---|---|---|---|
| GET | /books | list | View and search list |
| GET | /books/{id} | detail | View details |
| GET | /books/new | createForm | Display create form |
| POST | /books | create | Create book |
| GET | /books/{id}/edit | editForm | Display edit form |
| POST | /books/{id} | update | Update book from form |
| POST | /books/{id}/delete | delete | Request book deletion |
| POST | /books/{id}/publication | changePublication | Change publication status |

For REST APIs, updates typically use PUT or PATCH and deletions use DELETE. Standard HTML forms only send GET or POST; an application may use POST for update/delete forms, or configure a hidden method filter to support PUT/DELETE. Regardless of the choice, routes must be consistent and must not use GET for state-changing actions.

### 3.1. GET Must Be Safe

GET is used to read data and should not cause business side effects. For example:

- GET /books displays the list.
- GET /books/42 displays details.
- GET /books/42/delete must not actually delete the book.

If deletion happens on GET, browsers, crawlers, prefetching, or an accidentally opened link can trigger destructive operations. Deletion requires a state-changing request, typically POST in HTML forms or DELETE in APIs.

### 3.2. Routes Should Be Stable and Intuitive

Use plural nouns for collections and IDs for specific resources. Avoid creating routes based purely on Java method names or stuffing many parameters into the path when they are actually filters.

List filters typically live in the query string:

~~~text
/books?keyword=java&category=programming&page=0&size=20&sort=title
~~~

Query strings support bookmarking, sharing, and restoring search state. When filters change, reset page back to the first page to avoid the current page exceeding the new result range.

## 4. Designing Request and ViewModel Contracts

Do not bind entities directly to forms. Each request should contain only the data the client is allowed to send.

### 4.1. Search Form

~~~java
public record BookSearchForm(
    @Size(max = 100)
    String keyword,

    String category,

    @Min(0)
    Integer page,

    @Min(1)
    @Max(100)
    Integer size
) {}
~~~

page and size values need defaults in the Controller or a request mapper. The server must enforce a maximum size limit to prevent requests from asking for excessive data.

### 4.2. Create Book Form

~~~java
public record CreateBookForm(
    @NotBlank
    @Size(max = 160)
    String title,

    @NotBlank
    @Size(max = 20)
    String isbn,

    @NotNull
    UUID authorId,

    @NotNull
    UUID categoryId,

    @NotNull
    @DecimalMin("0.00")
    BigDecimal price,

    @NotBlank
    @Pattern(regexp = "[A-Z]{3}")
    @Size(max = 3)
    String currencyCode,

    @Size(max = 4000)
    String description
) {}
~~~

The form only accepts values users are permitted to provide. Tenant ID, creation date, creator, moderation status, and actual copy counts can be determined by the server or use case.

### 4.3. Update Book Form

~~~java
public record UpdateBookForm(
    @NotBlank
    @Size(max = 160)
    String title,

    @NotBlank
    @Size(max = 20)
    String isbn,

    @NotNull
    UUID authorId,

    @NotNull
    UUID categoryId,

    @NotNull
    @DecimalMin("0.00")
    BigDecimal price,

    @NotBlank
    @Pattern(regexp = "[A-Z]{3}")
    String currencyCode,

    @Size(max = 4000)
    String description,

    @NotNull
    Long version
) {}
~~~

The version field is used for optimistic locking. If the system does not yet need concurrent update control, this field may be omitted; once added, keep it in the contract and check for stale updates on the server.

### 4.4. ViewModels Are Not Request Objects

Data for the detail page can differ from the update form:

~~~java
public record BookDetailViewModel(
    UUID id,
    String title,
    String isbn,
    String authorName,
    String categoryName,
    String formattedPrice,
    String publicationStatus,
    boolean canEdit,
    boolean canDelete
) {}
~~~

A ViewModel can hold formatted strings and presentation flags. Flags like canEdit/canDelete only help the View show appropriate actions; the use case must still check permissions when an actual request is submitted.

## 5. Read Controller Actions

Read actions are usually simpler than write actions. The Controller receives parameters, calls the query service, and puts the results into the Model.

### 5.1. List and Search

~~~java
@Controller
@RequestMapping("/books")
public class BookController {
    private final BookQueryService bookQueries;
    private final BookCommandService bookCommands;

    public BookController(
        BookQueryService bookQueries,
        BookCommandService bookCommands
    ) {
        this.bookQueries = bookQueries;
        this.bookCommands = bookCommands;
    }

    @GetMapping
    public String list(
        @Valid @ModelAttribute("search") BookSearchForm search,
        BindingResult errors,
        Model model
    ) {
        if (errors.hasErrors()) {
            return "books/invalid-search";
        }

        int page = search.page() == null ? 0 : search.page();
        int size = search.size() == null ? 20 : search.size();

        var result = bookQueries.search(
            search.keyword(),
            search.category(),
            page,
            Math.min(size, 100)
        );

        model.addAttribute("result", result);
        return "books/list";
    }
}
~~~

In Spring MVC, BindingResult must come immediately after the validated parameter. If another parameter is placed in between, binding/validation errors may be handled unexpectedly.

The Controller caps size as an extra safeguard. In a real system, the request mapper or service should explicitly reject out-of-contract values instead of silently altering every input.

### 5.2. View Details

~~~java
@GetMapping("/{id}")
public String detail(
    @PathVariable UUID id,
    Model model
) {
    BookDetailViewModel book = bookQueries.getDetail(id);
    model.addAttribute("book", book);
    return "books/detail";
}
~~~

The query service can return a pre-built projection/ViewModel. The Controller does not need to load the entity and traverse author, category, or copy relationships manually. This avoids lazy loading issues and keeps the View contract clear.

If the book is not found, the query service can throw BookNotFoundException. An exception handler at the web boundary will convert that error into a 404 page or corresponding response.

## 6. Actions Displaying Create and Edit Forms

Displaying a form is a GET request. It does not write data. The Controller can prepare lists of authors, categories, or other options for the View.

### 6.1. Create Form

~~~java
@GetMapping("/new")
public String createForm(Model model) {
    model.addAttribute("form", new CreateBookForm(
        null, null, null, null, null, "VND", null
    ));
    model.addAttribute("authors", bookQueries.listAuthors());
    model.addAttribute("categories", bookQueries.listCategories());
    return "books/create";
}
~~~

Initializing a record with nulls must match the project's constructor and validation policies. You can use a factory or a mutable form class with a default constructor if the template engine requires binding that way.

### 6.2. Edit Form

~~~java
@GetMapping("/{id}/edit")
public String editForm(
    @PathVariable UUID id,
    Model model
) {
    UpdateBookForm form = bookQueries.getEditForm(id);
    model.addAttribute("form", form);
    model.addAttribute("authors", bookQueries.listAuthors());
    model.addAttribute("categories", bookQueries.listCategories());
    return "books/edit";
}
~~~

The query service needs to verify the user has permission to view the edit form and that the resource falls within allowed data scope. Do not rely on the edit link being shown only to admins on the detail page.

## 7. Create Book Action

The POST create action accepts the form, validates it, converts it to a command, and calls the use case. On success, the Controller typically redirects to the detail page.

~~~java
@PostMapping
public String create(
    @Valid @ModelAttribute("form") CreateBookForm form,
    BindingResult errors,
    Model model,
    RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        model.addAttribute("authors", bookQueries.listAuthors());
        model.addAttribute("categories", bookQueries.listCategories());
        return "books/create";
    }

    UUID id = bookCommands.create(
        new CreateBookCommand(
            form.title(),
            form.isbn(),
            form.authorId(),
            form.categoryId(),
            form.price(),
            form.currencyCode(),
            form.description()
        )
    );

    redirect.addFlashAttribute("message", "Book created.");
    return "redirect:/books/" + id;
}
~~~

The Controller does not check whether the ISBN exists by calling the repository directly. The command service/domain enforces business rules such as unique ISBN, valid author, and non-negative price.

### 7.1. Two Layers of Validation

Input validation and business rules are not completely identical:

| Type | Example | Typically Appropriate Location |
|---|---|---|
| Structural validation | Non-blank title, valid ISBN length | Request DTO / Bean Validation |
| Business validation | ISBN not yet used, author still active | Application/domain service |
| Authorization | User is allowed to create books in this library | Security/application layer |
| Data constraints | Unique ISBN in database | Database constraint + error handling |

A request can pass @Valid yet still fail due to a duplicate ISBN or locked author. The Controller needs to handle use case errors to display appropriate messages.

## 8. Update Book Action

The update action receives the ID from the route and editable fields from the form. Do not trust an ID or tenant submitted in the form when the server can determine them from the path and security context.

~~~java
@PostMapping("/{id}")
public String update(
    @PathVariable UUID id,
    @Valid @ModelAttribute("form") UpdateBookForm form,
    BindingResult errors,
    Model model,
    RedirectAttributes redirect
) {
    if (errors.hasErrors()) {
        model.addAttribute("authors", bookQueries.listAuthors());
        model.addAttribute("categories", bookQueries.listCategories());
        return "books/edit";
    }

    bookCommands.update(
        new UpdateBookCommand(
            id,
            form.title(),
            form.isbn(),
            form.authorId(),
            form.categoryId(),
            form.price(),
            form.currencyCode(),
            form.description(),
            form.version()
        )
    );

    redirect.addFlashAttribute("message", "Book updated.");
    return "redirect:/books/" + id;
}
~~~

The use case loads the existing book, checks permissions, and updates through business behavior. Do not create a new entity solely from the form and save it over the old entity, as that can drop internal fields, relationships, or state transition rules.

### 8.1. Concurrent Updates

Suppose two librarians open the edit form for the same book at the same time. The second saves after the first has already updated. Without concurrency control, the newer data can be silently overwritten.

JPA supports optimistic locking with @Version:

~~~java
@Entity
public class BookEntity {
    @Id
    private UUID id;

    @Version
    private Long version;

    private String title;
}
~~~

The @Version annotation protects against a write race occurring after the entity is loaded in the current transaction. For forms opened beforehand, the use case must also compare the submitted version with the current version before applying changes:

~~~java
BookEntity book = repository.findById(command.bookId())
    .orElseThrow(BookNotFoundException::new);

if (!Objects.equals(command.version(), book.getVersion())) {
    throw new StaleBookUpdateException();
}

Author author = authorRepository.getActive(command.authorId());
Category category = categoryRepository.getActive(command.categoryId());

book.updateDetails(
    command.title(),
    command.isbn(),
    author,
    category,
    new Money(command.price(), command.currencyCode()),
    command.description()
);
~~~

After this comparison step, @Version continues to protect against another transaction updating the record before the current transaction flushes. The application should map both stale-update cases into a message asking the user to reload the data. The version is managed by the server/database; the value sent from the form is merely a marker to detect stale forms, not a value permitted to be directly overwritten.

## 9. Delete and State-Change Actions

Deletion is a high-impact operation. The system needs to define hard delete vs. soft delete, deletion conditions, and permissions.

### 9.1. Confirm Deletion with GET, Execute with POST

GET can display a confirmation page:

~~~java
@GetMapping("/{id}/delete")
public String confirmDelete(@PathVariable UUID id, Model model) {
    model.addAttribute("book", bookQueries.getDeleteSummary(id));
    return "books/confirm-delete";
}
~~~

POST actually performs the operation:

~~~java
@PostMapping("/{id}/delete")
public String delete(
    @PathVariable UUID id,
    RedirectAttributes redirect
) {
    bookCommands.delete(id);
    redirect.addFlashAttribute("message", "Book deleted.");
    return "redirect:/books";
}
~~~

In HTML forms, a CSRF token is required when Spring Security is configured with CSRF protection. Do not disable CSRF just to make a form work. Delete permission checks must take place in the use case or server-side security policy.

### 9.2. Hard Delete or Archive?

A book may have appeared in borrowing history or transactions. Hard deletion can break references and audit trails. Many systems choose an archived status or deletedAt timestamp to hide the book from active lists while retaining history.

Deletion rules might include:

- Do not delete if the book is currently borrowed.
- Do not delete if circulating copies remain.
- Only administrators can delete.
- Allow archiving instead of hard deletion.
- Record an audit event for the modifying operation.

These decisions belong to business logic and should not be written solely inside the Controller.

### 9.3. State Changes Are Separate Use Cases

Do not let a general update form accept a status field and allow clients to switch to arbitrary states. Critical state transitions may need dedicated actions:

~~~java
@PostMapping("/{id}/publication")
public String changePublication(
    @PathVariable UUID id,
    @RequestParam PublicationAction action,
    RedirectAttributes redirect
) {
    bookCommands.changePublication(id, action);
    redirect.addFlashAttribute("message", "Publication status updated.");
    return "redirect:/books/" + id;
}
~~~

The use case verifies valid transitions. For example, a book pending review can be published or rejected; an archived book may not be republished without a restoration workflow. Do not let clients set arbitrary statuses directly.

## 10. Post/Redirect/Get and Preserving Form State

After a successful create or update POST, use **Post/Redirect/Get (PRG)**:

1. The browser sends POST.
2. The server processes and saves data.
3. The server returns a redirect.
4. The browser sends GET to the result page.

This avoids refreshing the result page and re-submitting the POST under normal behavior, and makes the final URL bookmarkable.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller as Controller
    participant Service as Command Service
    participant DB as Database

    User->>Browser: Submit create book form
    Browser->>Controller: POST /books
    Controller->>Service: create(command)
    Service->>DB: INSERT
    DB-->>Service: Book ID
    Service-->>Controller: Book ID
    Controller-->>Browser: 303 Redirect /books/{id}
    Browser->>Controller: GET /books/{id}
    Controller-->>Browser: 200 Details HTML
~~~

Spring can create a redirect via returning `"redirect:/books/" + id`. With redirects after POST, configure status codes and flash attribute behavior per framework settings. Flash attributes allow displaying a one-time notice on the subsequent GET request.

### 10.1. PRG Does Not Replace Idempotency

PRG reduces duplicate form submissions when refreshing after a redirect, but it does not guarantee a request is processed only once. Users can double-click buttons, browsers can retry on network errors, or clients can resend requests.

For creation operations with duplication risks, use business constraints such as unique ISBNs, idempotency keys, or appropriate duplicate-submission safeguards. A database unique constraint remains the final safeguard for uniqueness.

### 10.2. Preserving Data When Validation Fails

When a form is invalid, return the same View and preserve the user-entered data. The Controller needs to reload reference lists such as authors and categories; otherwise, templates may fail to render or lose selections.

Do not redirect after a validation failure if error details and BindingResult need to be preserved, unless the application has a dedicated mechanism for persisting form state.

## 11. Error Handling at the Controller Boundary

A Controller needs to distinguish error categories:

| Error | Example | Appropriate Response |
|---|---|---|
| Binding/validation | Negative price, blank title | Display form with field errors |
| Not found | Book ID does not exist | 404 page or API 404 |
| Forbidden | User lacks edit permission | 403 or access denied page |
| Conflict | Duplicate ISBN, stale version | 409 or conflict notice form |
| Business rule | Book is currently borrowed so cannot be deleted | Form/details with clear message |
| Unexpected error | Database unavailable | Generic error page, internal logging |

### 11.1. ControllerAdvice for Web Errors

~~~java
@ControllerAdvice
public class BookWebExceptionHandler {

    @ExceptionHandler(BookNotFoundException.class)
    public String handleNotFound() {
        return "error/404";
    }

    @ExceptionHandler(BookConflictException.class)
    public String handleConflict(Model model) {
        model.addAttribute(
            "message",
            "Book information has changed or conflicts with current data."
        );
        return "error/conflict";
    }
}
~~~

Condensed example. In a real application, handlers must distinguish HTML requests from REST API requests; do not return an HTML template for a JSON endpoint. Do not include stack traces, SQL, table names, or sensitive data in user-facing messages.

### 11.2. Business Errors Need Clear Codes or Types

Do not use a generic RuntimeException for every case. Errors like BookNotFound, DuplicateIsbn, BookCurrentlyBorrowed, and StaleBookUpdate have different meanings and may map to different UI behaviors.

User messages should be contextual, while internal logs record necessary technical details with a correlation ID. Do not pass raw database exception messages directly to the View.

## 12. Security and Authorization for Each Action

The Controller is the HTTP boundary, not the only layer protecting the application. Each use case must verify permission to perform the operation on the specific resource.

### 12.1. Authentication and Authorization

- Authentication identifies who the user is.
- Authorization determines whether that user is allowed to perform this action on this resource.

Method security such as @PreAuthorize can be used on application services or a dedicated security policy. Regardless of where checks live, they must be enforced server-side and apply to every adapter invoking the use case.

Example:

~~~java
@PreAuthorize("hasAuthority('BOOK_EDIT')")
public void update(UpdateBookCommand command) {
    // Load book, check tenant/ownership, and update
}
~~~

Checking only a broad role may be insufficient. Verify whether the book belongs to the library/tenant the user is permitted to manage.

### 12.2. CSRF for State-Changing Forms

With session cookie authentication, POST/PUT/DELETE forms require CSRF protection. Spring Security typically integrates tokens into form templates. Do not use GET for create, update, delete, or state changes.

CORS and CSRF are two different mechanisms. CORS does not replace CSRF protection for cookie-authenticated applications.

### 12.3. Mass Assignment

Do not accept BookEntity directly via @ModelAttribute. Use an allowlisted request DTO so clients can submit only permitted fields. Tenant ID, creator, moderation status, and version are controlled by the server per contract.

### 12.4. Per-ID Permission Checks

A user may be allowed to view certain books but not edit all of them. Each action must verify permissions on the supplied ID. Hiding edit/delete buttons in the View is purely a UX concern, not access control.

## 13. Pagination, Filtering, and Sorting in the List Action

The list action typically receives multiple query parameters. They must be bounded and normalized:

- Maximum length for keyword.
- Category accepts only supported values.
- Page is non-negative.
- Size has a default and maximum.
- Sort field uses an allowlist.
- Direction is only ASC or DESC.

Do not concatenate sort parameters directly into SQL. Sorting and filtering must be applied at the query layer before limiting the page. For large tables, consider offset or keyset pagination depending on how users navigate.

The Controller should not load the entire list and filter/sort in memory. The query service/repository should return a page or slice with an appropriate projection.

## 14. Splitting Controllers by Functional Scope

An oversized Controller might manage listing, importing, report exporting, author administration, moderation, borrowing/returning, and deletion. In that situation, every method pulls in many dependencies and becomes hard to test.

You can split by action group:

~~~text
books/
  web/
    BookPageController.java
    BookAdminController.java
    BookApiController.java
  application/
    query/
      SearchBooksService.java
      GetBookDetailService.java
    command/
      CreateBookService.java
      UpdateBookService.java
      DeleteBookService.java
      ChangePublicationService.java
  domain/
    Book.java
    ISBN.java
    PublicationStatus.java
  persistence/
    BookJpaRepository.java
    JpaBookQueryAdapter.java
~~~

There is no need to create one Controller per method. Split when action groups have different permissions, flows, or dependencies. For example, BookPageController serves read/search pages, BookAdminController handles administrative operations, and BookApiController exposes the JSON contract.

## 15. Testing Controllers and Actions

Tests should verify both the HTTP response and that the Controller calls the right use case. You do not need to start a real database just to test binding, validation, and View names.

### 15.1. Controller Slice Test with MockMvc

~~~java
@WebMvcTest(BookController.class)
class BookControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    BookQueryService bookQueries;

    @MockitoBean
    BookCommandService bookCommands;

    @Test
    void showsBookDetail() throws Exception {
        UUID id = UUID.randomUUID();

        given(bookQueries.getDetail(id))
            .willReturn(new BookDetailViewModel(
                id,
                "System Design",
                "9780000000001",
                "Nguyen An",
                "Technology",
                "250,000 VND",
                "PUBLISHED",
                true,
                true
            ));

        mockMvc.perform(get("/books/{id}", id))
            .andExpect(status().isOk())
            .andExpect(view().name("books/detail"))
            .andExpect(model().attributeExists("book"));
    }
}
~~~

The mock bean annotation name may depend on the Spring Boot version. Older projects may use @MockBean; newer versions may support @MockitoBean. Use the API matching your project's version.

### 15.2. Testing Validation

- Submit form with missing title.
- Submit malformed ISBN.
- Submit negative price.
- Verify the command service is not called when validation fails.
- Verify the form and reference lists are returned.
- Verify errors are attached to the right fields.

### 15.3. Testing Write Actions

- Successful book creation returns a redirect to details.
- Duplicate ISBN displays an appropriate conflict.
- Updating a book outside the tenant is rejected.
- Deleting a currently borrowed book fails per rules.
- Old version is handled as a stale update.
- Requests missing a CSRF token are rejected when CSRF protection is enabled.
- Unauthorized users cannot invoke actions even if they know the URL.

### 15.4. Integration and End-to-End Tests

Controller slice tests do not verify full wiring or SQL. Add integration tests for repositories, transactions, constraints, and optimistic locking. End-to-end tests can verify that a user completes a flow from the create book form to the detail page.

Do not use one large end-to-end test to replace all unit/controller tests. Each test type should focus on the boundary it verifies.

## 16. Common Mistakes When Designing Controllers

| Mistake | Consequence | Improvement |
|---|---|---|
| Controller contains all business logic | Long methods, hard to test and reuse | Call application service/use case |
| Controller calls SQL/JPA directly | Coupling to persistence | Use query/command service or port |
| Bind form to entity | Mass assignment and field overwrites | Allowlisted Request DTO |
| Use GET to delete or update | Can be triggered unintentionally | Use appropriate POST/PUT/PATCH/DELETE |
| Skip PRG after POST | Refresh can resubmit form | Redirect to GET after success |
| Only hide buttons by role | Endpoints can still be called directly | Server-side authorization |
| Do not bound page size | Requests can cause heavy load | Defaults, maximums, and validation |
| Return entity directly as JSON | Leaked fields, serialization cycles, schema coupling | Response DTO/projection |
| Use one Controller for every feature | Too many dependencies and responsibilities | Split by scope/use case |
| Catch all exceptions and return generic page | Lost error semantics, hard to debug | Clear exception types and mappings |
| Ignore concurrent updates | Newer data overwritten | Optimistic locking/versioning |
| Assume PRG guarantees single execution | Retries can still cause duplicate side effects | Unique constraints/idempotency where needed |

## 17. Book Management Controller Design Checklist

### Routes and Actions

- [ ] Routes and HTTP methods accurately reflect read/write operations.
- [ ] GET only reads and causes no side effects.
- [ ] Each action has one clear purpose.
- [ ] Method names express both the action and resource.
- [ ] Filters live in query parameters rather than stuffed into Controller logic.

### Requests and Responses

- [ ] Forms use request DTOs instead of persistence entities.
- [ ] BindingResult is placed immediately after the validated parameter.
- [ ] Views receive appropriate ViewModels/projections.
- [ ] API responses use DTOs and field allowlists.
- [ ] Tenant, audit, or internal fields are not leaked in output.

### Business Logic and Security

- [ ] Rules for ISBN, status, and deletion live in the application/domain layer.
- [ ] Authorization is checked on the server for the specific resource.
- [ ] Write forms have CSRF protection when using session cookies.
- [ ] Tenant/owner is derived from a trusted context.
- [ ] Concurrent updates are handled as required.
- [ ] Retry-prone operations have appropriate idempotency policies.

### Errors and Testing

- [ ] Validation errors return the form along with reference data.
- [ ] Not found, forbidden, conflict, and system errors are distinguished.
- [ ] Successful POST uses redirect via PRG where appropriate.
- [ ] Controller tests verify binding, use case invocation, and responses.
- [ ] Integration tests verify persistence, transactions, and constraints.
- [ ] Tests exist for access permissions, CSRF, and concurrent updates.

## 18. Conclusion

In the book management example, the Controller is the translation point between the HTTP protocol and application actions. Each action should accept input under a clear contract, validate data at the appropriate level, call a use case, and choose a View or response. Rules such as unique ISBNs, edit permissions, deletion conditions, and state transitions must be protected in the application/domain layer.

When boundaries are well designed, BookController stays readable and focused on request flow; request DTOs prevent clients from sending unwanted fields; ViewModels keep presentation contracts stable; application services enforce rules; and repositories manage persistence. Combining consistent routes, PRG, authorization, error handling, and layer-by-layer testing yields a scalable and reliable book management MVC flow.
