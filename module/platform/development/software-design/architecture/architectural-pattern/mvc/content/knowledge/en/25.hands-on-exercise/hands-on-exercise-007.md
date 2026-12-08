# Refactoring an Oversized Controller in an Existing Example

In this hands-on exercise, you will refactor a `BookController` that has accumulated too many responsibilities in a book management application built with **MODEL_VIEW_CONTROLLER (MVC)**. Currently, the Controller handles HTTP requests, checks permissions, queries repositories, executes business rules, writes audit logs, prepares View data, and decides response notices.

The goal is to move each responsibility back to its proper boundary: the Controller remains an HTTP adapter; the Application Service orchestrates use cases; the Domain Model protects book state and invariants; Repositories perform data access; and the Query Service and Presenter prepare data for the View. Throughout the refactoring, URLs, HTTP methods, View names, and observable application behavior must remain stable.

This exercise provides the baseline code, specific requirements, a refactoring sequence, structural suggestions, and acceptance criteria. You can apply it directly to a similar Spring MVC application or create a small project to practice.

## 1. Practice Objectives

After completing this exercise, you will be able to:

- Recognize signs that a Controller holds too many responsibilities.
- Separate HTTP handling from use case orchestration and business rules.
- Decouple form data from Domain Entities using Form Objects/Request DTOs.
- Move book creation, editing, and archiving logic into Application Services.
- Move state transition rules into the Domain Model or an appropriate Policy.
- Separate queries and presentation data from the Controller.
- Preserve existing routes, Views, redirects, statuses, and notices.
- Write tests protecting behavior before and after refactoring.

## 2. Context and Functional Requirements

You are working on a library administration page. Administrators can:

1. View the book list, search by keyword, and filter by genre.
2. Open the add-book form.
3. Create a book with ISBN, title, author, publisher, genre, and publication date.
4. Open the edit page and update book information.
5. Archive an active book.

Business rules for this example:

- The ISBN must be valid per the application's supported format and must not be duplicated.
- Title and author must not be blank.
- Publisher and genre must exist and be active.
- Only users with book management permissions may create, edit, or archive books.
- Archived books cannot continue to be edited like active books.
- Archiving an already archived book is not permitted.
- `id`, `createdAt`, `createdBy`, `status`, and audit metadata are system-managed; regular create/edit forms must not be able to submit and overwrite these fields.

These are the exercise rules. If your application has different policies, document the differences and stay consistent throughout the refactoring.

### HTTP Contract to Preserve

| Method | Route | Purpose | Current Outcome to Preserve |
|---|---|---|---|
| GET | `/admin/books` | List and filters | View `admin/books/list` |
| GET | `/admin/books/new` | Create book form | View `admin/books/form` |
| POST | `/admin/books` | Create book | Redirect to `/admin/books/{id}` on success; re-render form on input error |
| GET | `/admin/books/{id}/edit` | Edit book form | View `admin/books/form` |
| POST | `/admin/books/{id}` | Update book | Redirect to detail on success; re-render form on input error |
| POST | `/admin/books/{id}/archive` | Archive book | Redirect to list with result notice |
| GET | `/admin/books/{id}` | Book details | View `admin/books/detail` |

If your current project uses different routes, record the actual contract before refactoring and use it as your acceptance baseline.

## 3. Inspecting the Baseline Controller

Below is code intentionally written as an overloaded Controller. Some dependent classes are omitted to keep the focus on design issues.

```java
@Controller
@RequestMapping("/admin/books")
class BookController {

    private final BookRepository books;
    private final PublisherRepository publishers;
    private final GenreRepository genres;
    private final AuditLogRepository auditLogs;
    private final CurrentUser currentUser;
    private final Clock clock;
    private final BookFormatter formatter;

    BookController(
            BookRepository books,
            PublisherRepository publishers,
            GenreRepository genres,
            AuditLogRepository auditLogs,
            CurrentUser currentUser,
            Clock clock,
            BookFormatter formatter) {
        this.books = books;
        this.publishers = publishers;
        this.genres = genres;
        this.auditLogs = auditLogs;
        this.currentUser = currentUser;
        this.clock = clock;
        this.formatter = formatter;
    }

    @GetMapping
    String list(
            @RequestParam(required = false) String q,
            @RequestParam(required = false) UUID genreId,
            Model model) {

        List<Book> result = books.search(q, genreId);
        List<BookRow> rows = result.stream()
                .map(book -> new BookRow(
                        book.getId(),
                        book.getIsbn(),
                        book.getTitle(),
                        book.getAuthorName(),
                        book.getGenre().getName(),
                        formatter.statusLabel(book.getStatus()),
                        currentUser.canEdit(book)))
                .toList();

        model.addAttribute("books", rows);
        model.addAttribute("keyword", q);
        model.addAttribute("selectedGenreId", genreId);
        model.addAttribute("genres", genres.findAllActive());
        return "admin/books/list";
    }

    @GetMapping("/new")
    String newBook(Model model) {
        model.addAttribute("form", new BookForm());
        model.addAttribute("publishers", publishers.findAllActive());
        model.addAttribute("genres", genres.findAllActive());
        model.addAttribute("pageTitle", "Add new book");
        return "admin/books/form";
    }

    @PostMapping
    String create(
            @Valid @ModelAttribute("form") BookForm form,
            BindingResult errors,
            Model model,
            RedirectAttributes flash) {

        if (!currentUser.hasAuthority("BOOK_CREATE")) {
            throw new AccessDeniedException("No permission to create books");
        }

        if (errors.hasErrors()) {
            model.addAttribute("publishers", publishers.findAllActive());
            model.addAttribute("genres", genres.findAllActive());
            model.addAttribute("pageTitle", "Add new book");
            return "admin/books/form";
        }

        String normalizedIsbn = form.getIsbn().replace("-", "").trim();
        if (books.existsByIsbn(normalizedIsbn)) {
            errors.rejectValue("isbn", "book.isbn.duplicate",
                    "ISBN is already in use");
            model.addAttribute("publishers", publishers.findAllActive());
            model.addAttribute("genres", genres.findAllActive());
            model.addAttribute("pageTitle", "Add new book");
            return "admin/books/form";
        }

        Publisher publisher = publishers.findById(form.getPublisherId())
                .orElseThrow(() -> new IllegalArgumentException("Publisher not found"));
        Genre genre = genres.findById(form.getGenreId())
                .orElseThrow(() -> new IllegalArgumentException("Genre not found"));

        Book book = new Book();
        book.setIsbn(normalizedIsbn);
        book.setTitle(form.getTitle().trim());
        book.setAuthorName(form.getAuthorName().trim());
        book.setPublisher(publisher);
        book.setGenre(genre);
        book.setPublicationDate(form.getPublicationDate());
        book.setDescription(form.getDescription());
        book.setStatus(BookStatus.ACTIVE);
        book.setCreatedAt(clock.instant());
        book.setCreatedBy(currentUser.id());

        books.save(book);
        auditLogs.record(currentUser.id(), "BOOK_CREATED", book.getId());

        flash.addFlashAttribute("notice", "Book created successfully.");
        return "redirect:/admin/books/" + book.getId();
    }

    @GetMapping("/{id}/edit")
    String edit(@PathVariable UUID id, Model model) {
        Book book = books.findById(id).orElseThrow();
        if (!currentUser.canEdit(book)) {
            throw new AccessDeniedException("No permission to edit book");
        }

        BookForm form = new BookForm();
        form.setIsbn(book.getIsbn());
        form.setTitle(book.getTitle());
        form.setAuthorName(book.getAuthorName());
        form.setPublisherId(book.getPublisher().getId());
        form.setGenreId(book.getGenre().getId());
        form.setPublicationDate(book.getPublicationDate());
        form.setDescription(book.getDescription());

        model.addAttribute("form", form);
        model.addAttribute("publishers", publishers.findAllActive());
        model.addAttribute("genres", genres.findAllActive());
        model.addAttribute("pageTitle", "Edit book");
        return "admin/books/form";
    }

    @PostMapping("/{id}")
    String update(
            @PathVariable UUID id,
            @Valid @ModelAttribute("form") BookForm form,
            BindingResult errors,
            Model model,
            RedirectAttributes flash) {

        Book book = books.findById(id).orElseThrow();
        if (!currentUser.canEdit(book)) {
            throw new AccessDeniedException("No permission to edit book");
        }

        if (errors.hasErrors()) {
            model.addAttribute("publishers", publishers.findAllActive());
            model.addAttribute("genres", genres.findAllActive());
            model.addAttribute("pageTitle", "Edit book");
            return "admin/books/form";
        }

        String normalizedIsbn = form.getIsbn().replace("-", "").trim();
        if (books.existsByIsbnAndIdNot(normalizedIsbn, id)) {
            errors.rejectValue("isbn", "book.isbn.duplicate",
                    "ISBN is already used by another book");
            model.addAttribute("publishers", publishers.findAllActive());
            model.addAttribute("genres", genres.findAllActive());
            model.addAttribute("pageTitle", "Edit book");
            return "admin/books/form";
        }

        Publisher publisher = publishers.findById(form.getPublisherId())
                .orElseThrow(() -> new IllegalArgumentException("Publisher not found"));
        Genre genre = genres.findById(form.getGenreId())
                .orElseThrow(() -> new IllegalArgumentException("Genre not found"));

        book.setIsbn(normalizedIsbn);
        book.setTitle(form.getTitle().trim());
        book.setAuthorName(form.getAuthorName().trim());
        book.setPublisher(publisher);
        book.setGenre(genre);
        book.setPublicationDate(form.getPublicationDate());
        book.setDescription(form.getDescription());
        book.setUpdatedAt(clock.instant());
        book.setUpdatedBy(currentUser.id());

        books.save(book);
        auditLogs.record(currentUser.id(), "BOOK_UPDATED", book.getId());

        flash.addFlashAttribute("notice", "Book updated.");
        return "redirect:/admin/books/" + id;
    }

    @PostMapping("/{id}/archive")
    String archive(@PathVariable UUID id, RedirectAttributes flash) {
        Book book = books.findById(id).orElseThrow();
        if (!currentUser.hasAuthority("BOOK_ARCHIVE")) {
            throw new AccessDeniedException("No permission to archive book");
        }
        if (book.getStatus() == BookStatus.ARCHIVED) {
            flash.addFlashAttribute("error", "Book is already archived.");
            return "redirect:/admin/books";
        }

        book.setStatus(BookStatus.ARCHIVED);
        book.setUpdatedAt(clock.instant());
        book.setUpdatedBy(currentUser.id());
        books.save(book);
        auditLogs.record(currentUser.id(), "BOOK_ARCHIVED", book.getId());

        flash.addFlashAttribute("notice", "Book archived.");
        return "redirect:/admin/books";
    }

    @GetMapping("/{id}")
    String detail(@PathVariable UUID id, Model model) {
        Book book = books.findById(id).orElseThrow();
        model.addAttribute("book", book);
        model.addAttribute("statusLabel", formatter.statusLabel(book.getStatus()));
        model.addAttribute("canEdit", currentUser.canEdit(book));
        return "admin/books/detail";
    }
}
```

The code above intentionally packs many responsibilities into a single class. You do not need to keep exact method names or types if your actual project differs; use it as a scenario to identify design problems.

## 4. Analyzing Code Smells Before Refactoring

Read the Controller and mark lines belonging to each group:

| Smell | Example in Baseline Code | Resulting Problem |
|---|---|---|
| Controller accesses multiple repositories | `books`, `publishers`, `genres`, `auditLogs` | Handler knows too many persistence details |
| Business rules inside handler | Duplicate ISBN check, archive status check | Hard to reuse and prone to duplication in other APIs |
| Entity constructed manually in Controller | `new Book()` and numerous setters | Input, domain, and persistence are mixed |
| Inconsistent permission checks | `hasAuthority` and `canEdit` across methods | Easy to miss checks or apply inconsistent policies |
| Duplicated logic between create/update | ISBN normalization, publisher/genre lookup, audit logging | Changing a rule requires editing multiple places |
| Controller formats View data | `formatter.statusLabel(...)` | Mixes querying and presentation mapping |
| View receives entity directly | `model.addAttribute("book", book)` | Template depends on domain/persistence structure |
| Time management in Controller | `clock.instant()` | Use cases are hard to test and reuse |
| Unsemantic error handling | `orElseThrow()` or `IllegalArgumentException` | Hard to map 404, 409, and business errors consistently |

### Classification Exercise

Before proceeding, assign each operation below to one of these groups: HTTP adapter, Application Service, Domain Model/Policy, Repository/Infrastructure, or Presentation Mapper.

- Reading `id` from the path.
- Checking whether the request has a blank title.
- Identifying the current actor.
- Checking whether the actor has permission to archive a book.
- Checking whether an ISBN is already in use.
- Verifying the publisher is active.
- Transitioning a book from `ACTIVE` to `ARCHIVED`.
- Writing changes to the database.
- Converting `BookStatus.ACTIVE` into the label "Active".
- Selecting the `admin/books/detail` View.

Document the reason for each choice. Some operations require coordination: for example, the Controller obtains the actor from the security context, while the Application Service/Policy decides whether the actor may perform the action on a specific book.

## 5. Preparing Before Refactoring

Before moving code, record the behavior currently observed by users or clients.

### Document Current Behavior

| Scenario | Outcome to Record |
|---|---|
| GET list without filter | Book list and filter options |
| GET list with keyword/genre | Matching results, filter values preserved |
| GET create form | Empty form and publisher/genre options |
| Valid POST create | New book, audit record, redirect, and flash message |
| POST create missing title | Re-render form with field error; do not save |
| POST create duplicate ISBN | ISBN error; no new record created |
| GET edit form | Form pre-filled from current book |
| Valid POST update | Permitted fields updated and audit record written |
| POST update with another book's ISBN | ISBN error; existing data not overwritten |
| POST archive active book | Status transitions to `ARCHIVED`, audit record written |
| POST archive again | Reports already archived, no duplicate audit log |
| Unauthorized actor | Request rejected, data unchanged |
| Non-existent ID | 404 response per application contract |

### Writing Characterization Tests

If the project already has tests, run and understand them. If not, write tests protecting critical behaviors before refactoring. Tests do not need 100% line coverage; prioritize routes, validation, permissions, state transitions, and side effects.

Example Controller test:

```java
@WebMvcTest(BookController.class)
class BookControllerCharacterizationTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    BookRepository books;

    @MockitoBean
    PublisherRepository publishers;

    @MockitoBean
    GenreRepository genres;

    @MockitoBean
    AuditLogRepository auditLogs;

    @MockitoBean
    CurrentUser currentUser;

    @MockitoBean
    Clock clock;

    @MockitoBean
    BookFormatter formatter;

    @Test
    @WithMockUser
    void createWithMissingTitleRendersFormAgain() throws Exception {
        given(currentUser.hasAuthority("BOOK_CREATE")).willReturn(true);
        given(publishers.findAllActive()).willReturn(List.of());
        given(genres.findAllActive()).willReturn(List.of());

        mockMvc.perform(post("/admin/books")
                        .with(csrf())
                        .param("isbn", "9780306406157")
                        .param("title", "")
                        .param("authorName", "A. Author"))
                .andExpect(status().isOk())
                .andExpect(view().name("admin/books/form"))
                .andExpect(model().attributeHasFieldErrors("form", "title"));

        then(books).shouldHaveNoInteractions();
    }
}
```

This example illustrates validation testing in an MVC slice. Actual project dependencies may differ. If Spring Security enables CSRF, POST needs a valid token to reach the Controller.

## 6. Target Design After Refactoring

You do not need to create excessive classes merely to shrink the Controller. Establish just enough boundaries so each class has a clear responsibility.

```mermaid
flowchart TD
    subgraph Web[Presentation / Web]
        C[BookController]
        F[BookForm]
        VM[BookList / Detail / Form ViewModel]
        PM[BookPresenter / Mapper]
        C --> F
        C --> PM
        PM --> VM
    end

    subgraph App[Application]
        Q[BookQueryService]
        S[BookCommandService]
        P[BookPermissionPolicy]
    end

    subgraph Domain[Domain]
        B[Book]
        R[Book Rules / Status Transition]
    end

    subgraph Data[Infrastructure]
        BR[BookRepository]
        PR[Publisher / Genre Repository]
        AR[Audit Writer]
        DB[(Database)]
    end

    C --> Q
    C --> S
    S --> P
    S --> B
    B --> R
    Q --> BR
    S --> BR
    S --> PR
    S --> AR
    BR --> DB
    PR --> DB
    AR --> DB
```

### Expected Responsibilities

| Component | Responsibility | Should Not Do |
|---|---|---|
| `BookController` | Routing, bind input, call use case, select View/redirect | Compute business rules, write queries, assemble entities |
| `BookForm` | Represent user-permitted fields and input validation | Hold `createdBy`, `status`, or authoritative permissions |
| `BookCommandService` | Orchestrate create/update/archive, transactions, and app side effects | Know `Model`, `ModelAndView`, or template names |
| `BookQueryService` | Return projections for list/detail/edit | Mutate business state |
| `Book` | Protect domain state and behavior | Know HTTP or templates |
| `BookPermissionPolicy` | Check permissions by actor and book | Rely solely on hidden View buttons |
| Repository | Query and persist data | Decide user workflows |
| `BookPresenter` | Convert results/query projections into View data | Execute transactions or update the database |

## 7. Step 1 — Separate the Form Object from the Book Entity

Create `BookForm` containing only fields an admin may enter:

```java
public record BookForm(
        @NotBlank
        @Size(max = 20)
        String isbn,

        @NotBlank
        @Size(max = 200)
        String title,

        @NotBlank
        @Size(max = 160)
        String authorName,

        @NotNull
        UUID publisherId,

        @NotNull
        UUID genreId,

        LocalDate publicationDate,

        @Size(max = 4000)
        String description
) {}
```

If the application uses a mutable class for Spring form binding, keep getters and setters. If using Java records, verify your Spring version and binder support records properly.

Do not include the following fields in the regular Form Object:

- `id` — taken from the URL when editing.
- `status` — changed via a dedicated use case.
- `createdAt`, `createdBy`, `updatedAt`, `updatedBy` — managed by the system.
- `canEdit`, `canArchive` — presentation flags, not input.

Create a mapper converting the form into commands. Do not let the Controller call `new Book()` and set fields one by one as before.

**Action items:**

1. Create `BookForm`.
2. Update GET `/new` and GET `/{id}/edit` to supply the form.
3. Update POST create/update to accept `BookForm`.
4. Write a test submitting extra parameters like `status=ARCHIVED` or `createdBy=other-user` and verify those fields are not applied.

## 8. Step 2 — Create Commands and the Application Service

Create commands expressing application intent:

```java
public record CreateBookCommand(
        String isbn,
        String title,
        String authorName,
        UUID publisherId,
        UUID genreId,
        LocalDate publicationDate,
        String description,
        String actorId
) {}

public record UpdateBookCommand(
        UUID bookId,
        String isbn,
        String title,
        String authorName,
        UUID publisherId,
        UUID genreId,
        LocalDate publicationDate,
        String description,
        String actorId
) {}

public record ArchiveBookCommand(UUID bookId, String actorId) {}
```

Create a use case interface or a `BookCommandService` for smaller projects:

```java
public interface BookCommandService {
    UUID create(CreateBookCommand command);
    void update(UpdateBookCommand command);
    void archive(ArchiveBookCommand command);
}
```

The implementation coordinates the operations:

```java
@Service
class DefaultBookCommandService implements BookCommandService {

    private final BookRepository books;
    private final PublisherRepository publishers;
    private final GenreRepository genres;
    private final BookPermissionPolicy permissions;
    private final AuditWriter auditWriter;
    private final Clock clock;

    DefaultBookCommandService(
            BookRepository books,
            PublisherRepository publishers,
            GenreRepository genres,
            BookPermissionPolicy permissions,
            AuditWriter auditWriter,
            Clock clock) {
        this.books = books;
        this.publishers = publishers;
        this.genres = genres;
        this.permissions = permissions;
        this.auditWriter = auditWriter;
        this.clock = clock;
    }

    @Transactional
    public UUID create(CreateBookCommand command) {
        permissions.checkCanCreate(command.actorId());
        String isbn = ISBN.normalize(command.isbn());

        if (books.existsByIsbn(isbn)) {
            throw new DuplicateBookIsbnException(isbn);
        }

        Publisher publisher = publishers.findActiveById(command.publisherId())
                .orElseThrow(PublisherNotAvailableException::new);
        Genre genre = genres.findActiveById(command.genreId())
                .orElseThrow(GenreNotAvailableException::new);

        Book book = Book.create(
                isbn,
                command.title(),
                command.authorName(),
                publisher,
                genre,
                command.publicationDate(),
                command.description(),
                command.actorId(),
                clock.instant());

        Book saved = books.save(book);
        auditWriter.record(command.actorId(), "BOOK_CREATED", saved.getId());
        return saved.getId();
    }

    @Transactional
    public void update(UpdateBookCommand command) {
        Book book = books.findById(command.bookId())
                .orElseThrow(BookNotFoundException::new);
        permissions.checkCanEdit(command.actorId(), book);

        String isbn = ISBN.normalize(command.isbn());
        if (books.existsByIsbnAndIdNot(isbn, book.getId())) {
            throw new DuplicateBookIsbnException(isbn);
        }

        Publisher publisher = publishers.findActiveById(command.publisherId())
                .orElseThrow(PublisherNotAvailableException::new);
        Genre genre = genres.findActiveById(command.genreId())
                .orElseThrow(GenreNotAvailableException::new);

        book.updateDetails(
                isbn,
                command.title(),
                command.authorName(),
                publisher,
                genre,
                command.publicationDate(),
                command.description(),
                command.actorId(),
                clock.instant());

        books.save(book);
        auditWriter.record(command.actorId(), "BOOK_UPDATED", book.getId());
    }

    @Transactional
    public void archive(ArchiveBookCommand command) {
        Book book = books.findById(command.bookId())
                .orElseThrow(BookNotFoundException::new);
        permissions.checkCanArchive(command.actorId(), book);
        book.archive(command.actorId(), clock.instant());
        books.save(book);
        auditWriter.record(command.actorId(), "BOOK_ARCHIVED", book.getId());
    }
}
```

This is a guiding skeleton; `ISBN`, exceptions, repositories, and Domain Model methods must be defined in your project. You must add concurrency control and a database unique constraint for ISBN; pre-checking via query alone does not eliminate race conditions between two concurrent requests.

**Action items:**

1. Move create/update/archive into the service.
2. Retrieve the actor from `CurrentUser` in the Controller and pass it into the command.
3. Place transaction boundaries on the use cases.
4. Extract the audit writer as a dedicated dependency or meaningful port.
5. Verify the service does not depend on `Model`, `RedirectAttributes`, `HttpServletRequest`, or template names.

## 9. Step 3 — Move State Transitions into the Domain Model

The Controller currently assigns `BookStatus.ARCHIVED` directly. This change should be protected by domain behavior:

```java
public void archive(String actorId, Instant now) {
    if (status == BookStatus.ARCHIVED) {
        throw new BookAlreadyArchivedException(id);
    }
    if (status != BookStatus.ACTIVE) {
        throw new BookCannotBeArchivedException(id, status);
    }

    status = BookStatus.ARCHIVED;
    updatedBy = actorId;
    updatedAt = now;
}
```

Determine valid rules based on the exercise domain. If statuses such as `DRAFT`, `ACTIVE`, and `ARCHIVED` exist, define allowed transitions instead of assigning enums arbitrarily.

Similarly, `updateDetails()` can reject updating archived books. This enforces the rule even if another use case calls the Domain Model without going through the Controller.

### Testing the Domain Model

```java
@Test
void archivedBookCannotBeArchivedAgain() {
    Book book = anActiveBook();

    book.archive("admin-1", Instant.parse("2026-01-10T10:00:00Z"));

    assertThat(book.getStatus()).isEqualTo(BookStatus.ARCHIVED);
    assertThatThrownBy(() -> book.archive(
            "admin-1", Instant.parse("2026-01-10T10:01:00Z")))
            .isInstanceOf(BookAlreadyArchivedException.class);
}
```

`anActiveBook()` is a fixture you create. This test requires neither a Spring context nor a database.

## 10. Step 4 — Separate Queries and View Data

The Controller currently queries `Book` entities, extracts genre names, formats status labels, and checks permissions to build rows. Move reading into a Query Service and conversion into ViewModels.

Example contract:

```java
public interface BookQueryService {
    BookListViewModel search(BookSearchCriteria criteria, String viewerId);
    BookDetailViewModel getDetail(UUID id, String viewerId);
    BookEditData getForEdit(UUID id, String editorId);
}
```

ViewModels can look like:

```java
public record BookListItemViewModel(
        UUID id,
        String isbn,
        String title,
        String authorName,
        String genreName,
        String statusLabel,
        boolean canEdit
) {}

public record BookListViewModel(
        List<BookListItemViewModel> items,
        String keyword,
        UUID selectedGenreId,
        List<SelectOption> genres
) {}

public record BookDetailViewModel(
        UUID id,
        String isbn,
        String title,
        String authorName,
        String publisherName,
        String genreName,
        String statusLabel,
        boolean canEdit,
        boolean canArchive
) {}
```

The Query Service can use database projections to avoid loading the entire entity graph. A presenter/mapper converts enums into labels, dates into locale-formatted strings, and IDs into link data if needed.

Note: `canEdit` or `canArchive` only helps the View show or hide buttons. Use cases must still verify permissions at execution time.

**Action items:**

1. Create `BookSearchCriteria` for keyword and genre filters.
2. Create `BookListViewModel` and `BookDetailViewModel`.
3. Move read queries out of the Controller.
4. Switch View data to projections/DTOs instead of passing entities directly.
5. Test the mapper and query service within their own scopes.

## 11. Step 5 — Slim Down the Controller

After extracting services and queries, the Controller should focus on the HTTP boundary. Example POST create after refactoring:

```java
@PostMapping
String create(
        @Valid @ModelAttribute("form") BookForm form,
        BindingResult errors,
        Model model,
        RedirectAttributes flash) {

    if (errors.hasErrors()) {
        populateCreateForm(model);
        return "admin/books/form";
    }

    CreateBookCommand command = formMapper.toCreateCommand(
            form, currentUser.id());
    UUID id = commandService.create(command);

    flash.addFlashAttribute("notice", "Book created successfully.");
    return "redirect:/admin/books/" + id;
}
```

The code may still need to handle business errors such as a duplicate ISBN. You can catch specific exceptions to attach field errors, or use `@ControllerAdvice`/exception mappers to translate errors per the application contract. Never catch every `RuntimeException` and return the same generic message.

Example handling duplicate ISBN directly in the Controller to keep the form:

```java
try {
    UUID id = commandService.create(command);
    flash.addFlashAttribute("notice", "Book created successfully.");
    return "redirect:/admin/books/" + id;
} catch (DuplicateBookIsbnException ex) {
    errors.rejectValue("isbn", "book.isbn.duplicate", "ISBN is already in use");
    populateCreateForm(model);
    return "admin/books/form";
}
```

This is a good choice when you need to preserve the form and display a specific error. Another option is a dedicated exception handler or a typed `Result` from the use case. Pick one consistent convention for the application.

### Criteria for the Refactored Controller

- Does not call repositories directly.
- Does not manually construct or mutate Domain Entities.
- Contains no business state conditions.
- Does not manage transactions.
- Does not write audit logs directly.
- Does not perform complex formatting for the View.
- May bind input, call use cases/queries, choose Views or redirects, and handle errors at the HTTP boundary.

The Controller may still make protocol-level decisions such as returning `201`, `404`, redirecting, adding flash attributes, or re-rendering forms. That is the responsibility of a presentation adapter.

## 12. Step 6 — Preserve Form Data on Error

When the form is invalid, the Controller must reload the publisher and genre lists so the View can render. Create a small helper or `BookFormDataService`:

```java
private void populateCreateForm(Model model) {
    model.addAttribute("publishers", formData.publisherOptions());
    model.addAttribute("genres", formData.genreOptions());
    model.addAttribute("pageTitle", "Add new book");
}
```

If create and edit share the same template, provide the appropriate `formAction`, `pageTitle`, and `submitLabel` for each mode. Do not let the template guess from entities or call repositories.

Verify through tests:

- Validation errors still display valid user-entered values.
- Selection dropdowns remain populated.
- Errors attach to the right fields.
- The command service is not called on binding/validation errors.
- Sensitive fields, if any exist on the form, are not retained unnecessarily.

## 13. Step 7 — Standardize Errors and Security

When moving code, do not drop existing permission checks. Unify where each check happens:

| Check | Recommended Location |
|---|---|
| User is authenticated | Security filter/framework |
| User has general book admin permission | Authorization config or policy |
| User has permission to edit/archive a specific book | Application policy/use case |
| Form has blank title or invalid ISBN format | Form validation |
| Is the ISBN duplicated? | Application service + repository/database constraint |
| Is the book allowed to be archived in its current state? | Domain Model |

Hiding edit/archive buttons in the View is purely a UX aid. Direct requests must still be rejected if the actor lacks permission.

### Mapping Errors to HTTP/Views

| Error | Appropriate Response/View |
|---|---|
| Missing or malformed form fields | Re-render form, attach field errors |
| Book not found | 404 or not-found page |
| Insufficient permission | 403 or 404 per resource-protection policy |
| Duplicate ISBN | Re-render form with ISBN error or API 409 |
| Book is archived, cannot edit | 409 or appropriate business error page |
| Unexpected error | 500 with safe message and correlation ID |

Do not use `IllegalArgumentException` for every situation; semantic exceptions help mappers determine the right response and keep logs clearer.

## 14. Step 8 — Ensure Transactions and Auditing

Create, update, and archive are state-changing use cases. Determine which operations must commit together:

- Must saving the Book and writing the audit record share the same transaction?
- Does the audit writer write to the same database or call an external system?
- If sending a notification after creating a book, should it happen before or after commit?
- If a request is retried due to a timeout, is the operation safe to retry?

If the audit record resides in the same database and is mandatory, it can be written inside the use case transaction. If emitting events or calling external services, consider a transactional outbox or appropriate retry mechanism; do not keep a database transaction open while waiting on network calls unnecessarily.

Do not mechanically move `auditLogs.record()` into the service without determining its atomicity and failure semantics.

## 15. Step 9 — Complete Tests After Refactoring

Organize tests by responsibility:

| Test | Scope | Verification Example |
|---|---|---|
| Controller slice | Routes, binding, Views, redirects | Valid POST calls the exact command service |
| Form validation | Invalid input and form preservation | Blank title shows error and option lists |
| Command service | Permissions, repositories, transaction flow | Unauthorized actor does not save book |
| Domain unit test | Rules and state transitions | Archived book cannot be archived again |
| Query service | Data per View | List contains only needed fields |
| Presenter/Mapper | Formatting and field exposure | Does not expose `createdBy` in ViewModel |
| Repository integration | Unique ISBN and persistence mapping | Cannot save duplicate ISBN under concurrent requests |
| End-to-end | User journey | Create book, redirect, view details, and archive |

### Example Application Service Test

```java
@ExtendWith(MockitoExtension.class)
class DefaultBookCommandServiceTest {

    @Mock BookRepository books;
    @Mock PublisherRepository publishers;
    @Mock GenreRepository genres;
    @Mock BookPermissionPolicy permissions;
    @Mock AuditWriter auditWriter;

    @Test
    void refusesCreateWhenActorHasNoPermission() {
        var service = new DefaultBookCommandService(
                books, publishers, genres, permissions, auditWriter,
                Clock.fixed(Instant.parse("2026-01-10T10:00:00Z"), ZoneOffset.UTC));

        doThrow(new AccessDeniedException("forbidden"))
                .when(permissions).checkCanCreate("user-1");

        var command = new CreateBookCommand(
                "9780306406157", "Clean Code", "Robert C. Martin",
                UUID.randomUUID(), UUID.randomUUID(), null, "Description", "user-1");

        assertThatThrownBy(() -> service.create(command))
                .isInstanceOf(AccessDeniedException.class);

        verifyNoInteractions(books, publishers, genres, auditWriter);
    }
}
```

The test assumes the policy throws an exception on insufficient permission. In real code, adjust exception and command types to match your design. The test verifies the service does not read or write repositories after the policy rejects the request.

### Example Controller Test After Decoupling Dependencies

```java
@WebMvcTest(BookController.class)
class BookControllerTest {

    @Autowired MockMvc mockMvc;
    @MockitoBean BookCommandService commands;
    @MockitoBean BookQueryService queries;
    @MockitoBean BookFormDataService formData;
    @MockitoBean CurrentUser currentUser;

    @Test
    @WithMockUser
    void createValidFormCallsCommandAndRedirects() throws Exception {
        UUID id = UUID.randomUUID();
        given(currentUser.id()).willReturn("admin-1");
        given(commands.create(any(CreateBookCommand.class))).willReturn(id);
        given(formData.publisherOptions()).willReturn(List.of());
        given(formData.genreOptions()).willReturn(List.of());

        mockMvc.perform(post("/admin/books")
                        .with(csrf())
                        .param("isbn", "9780306406157")
                        .param("title", "Clean Code")
                        .param("authorName", "Robert C. Martin")
                        .param("publisherId", UUID.randomUUID().toString())
                        .param("genreId", UUID.randomUUID().toString()))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/admin/books/" + id));

        then(commands).should().create(any(CreateBookCommand.class));
    }
}
```

This is a skeleton test. If the Form Object has additional constraints, supply valid inputs. Verify that `CurrentUser` is sourced from the security context matching your project's setup; never let tests simulate identity via a request parameter.

## 16. Exercise Execution Sequence

Follow these milestones and commit after each one if using Git:

1. **Survey:** read the baseline Controller, list code smells, and document the HTTP contract.
2. **Protect behavior:** run existing tests or add characterization tests for create/update/archive.
3. **Separate input:** create the Form Object, restrict fields, and verify validation.
4. **Extract use cases:** create Commands and Application Services for create/update/archive.
5. **Protect the Domain Model:** move state rules and behavior into `Book`/Policy.
6. **Extract queries:** create the Query Service and ViewModels for list/detail/edit.
7. **Slim the Controller:** keep only binding, service calls, View/redirect selection, and web error handling.
8. **Standardize errors/permissions:** verify 404, 403, 409, validation, and auditing.
9. **Re-test:** run appropriate Controller, service, domain, repository, and end-to-end tests.
10. **Review:** search for repository calls, transaction annotations, and domain conditions left in the Controller.

Do not refactor all methods at once without protective tests. You can finish create first, then apply the same structure to update and archive.

## 17. Acceptance Criteria

<badge>Definition of Done</badge>

| Criterion | Passed When |
|---|---|
| Controller | Does not access repositories directly and contains no business state rules |
| Form Object | Accepts only permitted fields; does not arbitrarily bind system IDs, status, or audit fields |
| Application Service | Implements create/update/archive use cases and manages transactions appropriately |
| Domain Model | Contains update/archive behavior with valid transition checks |
| Query Service | Provides tailored data for list/detail/edit |
| Presentation | Views receive DTOs/ViewModels rather than depending on unnecessary entity graphs |
| Authorization | Permissions are checked server-side per operation and resource |
| Error handling | Validation, not found, forbidden, conflict, and unexpected errors are distinguished |
| Behavior | URLs, methods, Views, redirects, and notices match the documented contract |
| Tests | Controller, use case, domain, and query/mapper tests align with boundaries |

### Self-Scoring Rubric

| Category | Max Points |
|---|---:|
| Code smell analysis and baseline contract | 10 |
| Form Object separation and mass assignment prevention | 15 |
| Use case / Application Service extraction | 20 |
| Domain Model and state transitions | 15 |
| Query Service and ViewModels | 15 |
| Preserving routes, Views, and error behavior | 10 |
| Tests and permission verification | 15 |
| **Total** | **100** |

Self-assessment guide: 80 points or higher indicates strong completion; if lower, prioritize fixing business boundaries and permission tests before optimizing class counts.

## 18. Self-Assessment Questions

1. Why should a form not bind directly to the `Book` entity?
2. Does duplicate ISBN checking belong to input validation or application rules? Why is a database constraint needed?
3. Where should the Controller get the actor, and in what form should it pass it to the use case?
4. Where should the rule forbidding archiving an already archived book reside?
5. Why does `canEdit` in a ViewModel not replace backend authorization?
6. When validation fails, why must publisher and genre options be reloaded?
7. What is the difference between `BookListViewModel` and `BookDetailViewModel`?
8. Which steps should the archive transaction include?
9. When should a global exception handler be used, and when should the Controller keep the form to show field errors?
10. How do you prove that refactoring did not alter HTTP behavior?

## 19. Extension Challenges

After completing the core requirements, pick one or more of the following:

- **Pagination and filtering:** convert the list query to a paginated projection; preserve filters in the URL.
- **ISBN concurrency:** handle two nearly simultaneous requests creating the same ISBN using a unique constraint and proper error mapping.
- **Audit outbox:** if audits/events must be emitted externally, design an outbox so events are not lost after commit.
- **Cover images:** decouple uploads from the Controller via a storage port; validate size, actual MIME type, and filenames.
- **JSON API:** add a REST Controller reusing the same Application Service while returning Response DTOs separate from HTML ViewModels.
- **Architecture tests:** use ArchUnit to prevent the Domain from depending on Spring Web or template frameworks.
- **Resource-level authorization:** write tests for a user with general admin rights who is denied editing books belonging to another scope.

## Conclusion

Refactoring `BookController` shows that oversized Controllers usually result from mixing many concerns in one place: HTTP handling, validation, querying, business logic, transactions, auditing, and presentation. Start by documenting the current contract and writing tests to protect behavior. Then extract Form Objects, Commands, Application Services, Domain behavior, Query Services, and ViewModels according to actual needs.

The expected outcome is not merely a shorter Controller. A sound design lets use cases be invoked from multiple adapters, lets the Domain Model protect its own state, gives Views tailored data, and allows tests to verify each boundary independently. Preserve observable behavior throughout refactoring so structural improvements never introduce unintended changes for users.
