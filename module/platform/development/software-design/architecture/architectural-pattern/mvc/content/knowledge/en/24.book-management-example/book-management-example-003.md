# Defining Views, Form Data, and Presentation Data

In a book management application using the **MODEL_VIEW_CONTROLLER (MVC)** architecture, each screen needs different data, and each form should accept only the fields the user is allowed to enter. The list page needs title, author, genre, and pagination details; the detail page additionally needs description, publisher, and publication date; the create or edit book form needs input fields along with selection lists such as genres and publishers.

If a single `Book` object is used for every purpose, the application easily mixes business data, form input data, and UI-only presentation data. That can cause forms to accept internal fields such as `status`, `createdAt`, or `approvedBy`; force the View to format data itself; or force the Controller to load unnecessary information.

This lesson uses the book management example to identify three data groups: **book domain data**, **form input data**, and **presentation data for the View**. From there, we select appropriate Views, design Form Objects and ViewModels, and organize the Controller – Application Service – Repository – View flow in a Spring MVC application.

## 1. Identifying Screens Based on User Tasks

Before designing classes or templates, identify what users need to do. For basic book management features, you can start with the following screens:

| View | Purpose | Key Data to Display |
|---|---|---|
| Book list | Browse, search, and filter books | Book ID, title, author, genre, display status, pagination |
| Book details | View complete information of a book | ISBN, title, author, publisher, publication date, description, genre |
| Create book | Enter information to add a new book | Allowed input fields and genre/publisher options |
| Edit book | Edit information of an existing book | Form pre-filled with current data and relevant options |
| Operation result | Notification after create/edit/delete | Message, book ID, or link to details |

Some applications may add Views for receiving stock, managing copies, borrowing history, or approvals. Do not mechanically create one separate View per endpoint. Create Views based on user tasks and needed information; a single View can be served by multiple requests, such as GET to display the form and POST to handle submission and re-render on error.

### Basic Navigation Diagram

```mermaid
flowchart TD
    L[Book list] -->|Select a book| D[Book details]
    L -->|Add book| N[Create book form]
    D -->|Edit| E[Edit book form]
    N -->|Valid submit| D
    E -->|Valid submit| D
    N -->|Validation error| N
    E -->|Validation error| E
    D -->|Back| L
```

## 2. Distinguishing the Three Data Groups

In this example, domain data, form data, and presentation data must be clearly separated.

### Domain Data (Book Domain Data)

This is data describing a book in the system and governed by business rules. For example:

- `BookId`: book identifier.
- `ISBN`: publication identifier, if required by the business.
- `title`: book title.
- `author`: author or list of authors.
- `publisherId`: associated publisher.
- `genreId`: genre.
- `publicationDate`: publication date.
- `description`: content description.
- `status`: business status such as draft, active, or discontinued.
- `createdAt`, `updatedAt`: timestamps recorded by the system.

Not every field is entered by the user. `BookId`, `createdAt`, and `updatedAt` are typically managed by the system. `status` may be changed by a separate use case or an authorized user, rather than being accepted from a standard create/edit form.

### Form/Input Data

This is data submitted by the user from the browser. For example, a create book form may accept:

- ISBN.
- Title.
- Author name or list of authors per form contract.
- Selected publisher.
- Selected genre.
- Publication date.
- Description.

A Form Object represents the exact set of allowed input fields for an operation. Create and edit forms can share a structure if their fields and rules are identical; if they differ significantly, use two separate Form Objects.

### Presentation Data

This is data prepared specifically for the View to render. For example:

- Genre name instead of `genreId`.
- Publisher name instead of `publisherId`.
- Publication date formatted as `dd/MM/yyyy` or according to user locale.
- Status converted to a label such as "Active".
- Cover image URL.
- Filtered, sorted, and paginated book list.
- Option lists for genre/publisher dropdowns.
- Action visibility flags such as `canEdit` or `showDeleteAction`.

Presentation Data does not have to be a copy of the entity. It can combine data from multiple sources, omit internal fields, and format values for the View's context.

### Comparison Table

| Criterion | Domain Data | Form Data | Presentation Data |
|---|---|---|---|
| Purpose | Describe book state in the system | Receive user intent and entered input | Display information tailored to View needs |
| Example | `Book`, `ISBN`, `BookStatus` | `BookForm`, `CreateBookRequest` | `BookListItemViewModel`, `BookDetailViewModel` |
| Source | Domain/application and persistence | HTTP form/request | Query service and presentation mapper |
| Ownership | Business rules and system | Sent by client but verified by server | Prepared by server per View and permissions |
| Varies by View? | Usually no | May differ per operation | Yes, per each View's needs |
| Used as source of truth? | Yes, per authoritative model and persistence | No | No |

## 3. Do Not Bind Forms Directly to the Book Entity

An approach that is easy to start with but carries risk is binding requests directly into the entity:

```java
@PostMapping("/books")
String create(@ModelAttribute Book book) {
    bookRepository.save(book);
    return "redirect:/books";
}
```

The problem is that the entity may contain attributes the form has no right to change, such as `id`, `status`, `createdAt`, `createdBy`, or `archived`. A client can inject those fields into the request even if the UI does not render them. If the binder updates these attributes, the application is exposed to mass assignment.

In addition, entities often have persistence relationships, lazy proxies, or business-only fields that the View does not need. Using the same object for HTTP binding, domain behavior, and persistence causes changes in one place to easily affect others.

Create a Form Object containing only allowed input fields. The Controller converts the Form Object into a Command; the application service loads authoritative data and creates/updates `Book` through domain behavior.

## 4. Designing Form Objects for Create and Edit

Example using a Java record to illustrate a Form Object:

```java
public record BookForm(
        @NotBlank(message = "Please enter ISBN")
        @Size(max = 20, message = "ISBN must not exceed 20 characters")
        String isbn,

        @NotBlank(message = "Please enter book title")
        @Size(max = 200, message = "Title must not exceed 200 characters")
        String title,

        @NotBlank(message = "Please enter author name")
        @Size(max = 160)
        String authorName,

        @NotNull(message = "Please select a publisher")
        UUID publisherId,

        @NotNull(message = "Please select a genre")
        UUID genreId,

        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate publicationDate,

        @Size(max = 4000)
        String description
) {
    public static BookForm empty() {
        return new BookForm("", "", "", null, null, null, "");
    }
}
```

These limits are illustrative and should be adjusted to match product rules and real data. For example, ISBN may have its own normalization/checksum rules; publication date may be optional or subject to business time constraints.

The form does not contain `id`, `status`, `createdAt`, or `createdBy`. On edit, `id` is taken from the path variable; the actor is obtained from the authentication context; and status is managed via a separate use case if needed.

### Do Create and Edit Need Two Form Objects?

A shared `BookForm` can be used if both operations share the exact same fields and rules. However, if creating requires ISBN while editing keeps the old ISBN, or editing adds an internal notes field, separate `CreateBookForm` and `UpdateBookForm` so the contracts remain explicit.

Do not share a single form just because two screens look similar. Consider the permissions, lifecycle, and rules of each use case.

## 5. Auxiliary Data for Forms

A book form does not contain only user-entered data. Selection fields usually require auxiliary data from the server:

- List of active genres.
- List of active publishers.
- Default values or recent selections.
- Guidance, units, or formatting hints.

Example `BookFormPageViewModel`:

```java
public record SelectOption(UUID value, String label) {}

public record BookFormPageViewModel(
        BookForm form,
        List<SelectOption> publishers,
        List<SelectOption> genres,
        String pageTitle,
        String submitLabel
) {}
```

Here:

- `form` holds user-entered data or initial values.
- `publishers` and `genres` provide options for dropdowns.
- `pageTitle` and `submitLabel` support rendering.

In Spring MVC, individual attributes can be added to `Model` instead of creating a wrapper record. Using a ViewModel groups the View's data into an explicit contract, especially when the form requires substantial auxiliary data.

### Selection Data Is Not Trusted Input

The browser submits `publisherId` or `genreId` from the current options, but users can manually tamper with the request. The application service must verify that the ID exists, is active, and that the user is permitted to use it in the current context. Never assume an option that once appeared in a dropdown is definitely valid at submission time.

## 6. Defining ViewModels for Each Screen

Each View should receive just enough data for its job. For example:

### Book List ViewModel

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
        List<SelectOption> genres,
        int page,
        int totalPages,
        long totalItems
) {}
```

The list does not need full descriptions, change history, or persistence relationships of every book. The query service can return projections containing only the columns required for display.

### Book Detail ViewModel

```java
public record BookDetailViewModel(
        UUID id,
        String isbn,
        String title,
        String authorName,
        String publisherName,
        String genreName,
        String publicationDateText,
        String description,
        String statusLabel,
        String coverImageUrl,
        boolean canEdit,
        boolean canArchive
) {}
```

The detail page needs more information than the list. Fields `canEdit` and `canArchive` only decide whether the UI displays the actions. The backend must still verify permissions and state when handling requests.

### Book Form Page ViewModel

```java
public record BookFormPageViewModel(
        BookForm form,
        List<SelectOption> publishers,
        List<SelectOption> genres,
        String heading,
        String submitLabel,
        boolean editing
) {}
```

The Form View needs initial values, options, and action labels. It does not need to receive the entire `Book` entity.

## 7. Data Matrix Across Views

A matrix helps identify which data must be queried, which data the user inputs, and which data is for display only.

| Data | List | Details | Create Form | Edit Form |
|---|---:|---:|---:|---:|
| Book ID | Yes | Yes | No | From URL |
| ISBN | Yes | Yes | Input | Initial input |
| Title | Yes | Yes | Input | Initial input |
| Author | Yes | Yes | Input | Initial input |
| Publisher name | Yes | Yes | Option label | Option label |
| `publisherId` | Possibly for filter | Possibly for link | Input selection | Input selection |
| Genre name | Yes | Yes | Option label | Option label |
| `genreId` | Possibly for filter | Possibly for link | Input selection | Input selection |
| Publication date | Can be shortened | Yes | Input | Initial input |
| Description | Usually no | Yes | Input | Initial input |
| Business status | Label | Label | Not accepted by default | Not accepted by default |
| `createdAt`/`updatedAt` | No | Can be displayed | No | No |
| Pagination | Yes | No | No | No |
| Field errors | No | No | On submit error | On submit error |
| Genre/publisher lists | Filter option | Not necessarily | Yes | Yes |

Entries marked "possibly" depend on product needs. For example, the list may use `genreId` in the filter URL while displaying only `genreName`.

## 8. Organizing the Controller for the Views

A `BookController` can handle book-related routes. The Controller prepares presentation data and translates forms into use case calls; it does not execute business rules itself.

| HTTP | Route | Purpose | View/Response |
|---|---|---|---|
| GET | `/books` | View and search the list | `books/list` |
| GET | `/books/{id}` | View details | `books/detail` |
| GET | `/books/new` | Display create form | `books/form` |
| POST | `/books` | Process creation | Redirect or render form errors |
| GET | `/books/{id}/edit` | Display edit form | `books/form` |
| POST | `/books/{id}` | Process update | Redirect or render form errors |

These are illustrative server-rendered routes. A JSON API can use different routes and response DTOs, while still keeping input/output contracts separated from the Domain Entity.

### Illustrative Controller

```java
@Controller
@RequestMapping("/books")
class BookController {

    private final BookQueryService queries;
    private final BookApplicationService books;
    private final BookFormDataService formData;
    private final CurrentUser currentUser;

    BookController(
            BookQueryService queries,
            BookApplicationService books,
            BookFormDataService formData,
            CurrentUser currentUser) {
        this.queries = queries;
        this.books = books;
        this.formData = formData;
        this.currentUser = currentUser;
    }

    @GetMapping("/new")
    String newBook(Model model) {
        model.addAttribute("form", BookForm.empty());
        addFormOptions(model);
        model.addAttribute("formAction", "/books");
        model.addAttribute("pageTitle", "Add New Book");
        model.addAttribute("submitLabel", "Create Book");
        return "books/form";
    }

    @PostMapping
    String create(
            @Valid @ModelAttribute("form") BookForm form,
            BindingResult errors,
            Model model,
            RedirectAttributes flash) {

        if (errors.hasErrors()) {
            addFormOptions(model);
            model.addAttribute("formAction", "/books");
            model.addAttribute("pageTitle", "Add New Book");
            model.addAttribute("submitLabel", "Create Book");
            return "books/form";
        }

        BookId id = books.create(BookFormMapper.toCreateCommand(
                form, currentUser.userId()));
        flash.addFlashAttribute("notice", "Book created successfully.");
        return "redirect:/books/" + id.value();
    }

    @GetMapping("/{id}/edit")
    String edit(@PathVariable UUID id, Model model) {
        BookEditData data = queries.getForEdit(new BookId(id), currentUser.userId());
        model.addAttribute("form", BookFormMapper.toForm(data));
        addFormOptions(model);
        model.addAttribute("formAction", "/books/" + id);
        model.addAttribute("pageTitle", "Edit Book");
        model.addAttribute("submitLabel", "Save Changes");
        return "books/form";
    }

    @PostMapping("/{id}")
    String update(
            @PathVariable UUID id,
            @Valid @ModelAttribute("form") BookForm form,
            BindingResult errors,
            Model model,
            RedirectAttributes flash) {

        if (errors.hasErrors()) {
            addFormOptions(model);
            model.addAttribute("formAction", "/books/" + id);
            model.addAttribute("pageTitle", "Edit Book");
            model.addAttribute("submitLabel", "Save Changes");
            return "books/form";
        }

        books.update(new BookId(id), BookFormMapper.toUpdateCommand(
                form, currentUser.userId()));
        flash.addFlashAttribute("notice", "Book updated.");
        return "redirect:/books/" + id;
    }

    private void addFormOptions(Model model) {
        model.addAttribute("publishers", formData.publisherOptions());
        model.addAttribute("genres", formData.genreOptions());
    }
}
```

This is a structural illustration; the mapper, query service, `CurrentUser`, and application service are components to be defined per project. The key point is that the Controller only coordinates the request, preserves form data on validation failure, reloads options, and calls the use case when input is valid.

In Spring MVC, `BindingResult` must be placed immediately after the corresponding `@Valid` parameter. If placed in the wrong position, the framework may throw an exception instead of letting the Controller handle form errors as expected.

## 9. View Using Form Object and Selection Data

Example Thymeleaf template for the create/edit form:

```html
<form th:action="${formAction}" th:object="${form}" method="post">
  <h1 th:text="${pageTitle}">Add New Book</h1>

  <label for="isbn">ISBN</label>
  <input id="isbn" type="text" th:field="*{isbn}">
  <p th:if="${#fields.hasErrors('isbn')}"
     th:errors="*{isbn}">ISBN error</p>

  <label for="title">Title</label>
  <input id="title" type="text" th:field="*{title}">
  <p th:if="${#fields.hasErrors('title')}"
     th:errors="*{title}">Title error</p>

  <label for="authorName">Author</label>
  <input id="authorName" type="text" th:field="*{authorName}">

  <label for="publisherId">Publisher</label>
  <select id="publisherId" th:field="*{publisherId}">
    <option value="">-- Select publisher --</option>
    <option th:each="publisher : ${publishers}"
            th:value="${publisher.value}"
            th:text="${publisher.label}"></option>
  </select>

  <label for="genreId">Genre</label>
  <select id="genreId" th:field="*{genreId}">
    <option value="">-- Select genre --</option>
    <option th:each="genre : ${genres}"
            th:value="${genre.value}"
            th:text="${genre.label}"></option>
  </select>

  <label for="publicationDate">Publication date</label>
  <input id="publicationDate" type="date" th:field="*{publicationDate}">

  <label for="description">Description</label>
  <textarea id="description" th:field="*{description}"></textarea>

  <button type="submit" th:text="${submitLabel}">Save</button>
</form>
```

The template does not need to know whether `Book` is persisted with JPA or which database is used. It only knows the contract: `form`, `publishers`, `genres`, `pageTitle`, and `submitLabel`.

### Sharing a Template Between Create and Edit

You can pass `formAction` or use different routes for create/update. The example above illustrates the form; the edit form needs the action `/books/{id}`. You can add `formAction` to the ViewModel and use `th:action` with the prepared value, or create two small templates sharing a form fragment. Choose a readable approach and avoid constructing URLs arbitrarily from untrusted data.

## 10. Preserving Form Data When Validation Fails

When a user enters an invalid field, the application should preserve the valid fields so they can continue editing. In Spring MVC, `BindingResult` stores binding/validation errors along with the bound values. When re-rendering the form, the Controller must reload auxiliary data such as genres and publishers.

Processing flow:

```mermaid
sequenceDiagram
    actor User as User
    participant Browser
    participant Controller as BookController
    participant Validator
    participant Service as BookApplicationService
    participant View as books/form

    User->>Browser: Submit book form
    Browser->>Controller: POST /books
    Controller->>Validator: Bind and validate BookForm
    alt Has errors
        Validator-->>Controller: BindingResult with errors
        Controller->>Controller: Reload publishers and genres
        Controller-->>View: Form + errors + options
        View-->>Browser: Re-render form
        Browser-->>User: Keep valid values, highlight error fields
    else Valid
        Validator-->>Controller: Valid input
        Controller->>Service: create(command)
        Service-->>Controller: BookId
        Controller-->>Browser: Redirect to book details
    end
```

Do not blindly preserve every field. If a form contains passwords, tokens, sensitive data, or payment details, clear or handle them separately on re-render. In a book management form, ISBN and title can be preserved; internal fields such as approval status should not appear in the form if the user is not allowed to edit them.

## 11. Converting Form Object to Command

The Form Object reflects the input interface. The Command reflects application intent. The two structures may look similar initially, but they are not required to be identical.

```java
public record CreateBookCommand(
        String isbn,
        String title,
        String authorName,
        PublisherId publisherId,
        GenreId genreId,
        LocalDate publicationDate,
        String description,
        UserId actorId
) {}

public record UpdateBookCommand(
        String isbn,
        String title,
        String authorName,
        PublisherId publisherId,
        GenreId genreId,
        LocalDate publicationDate,
        String description,
        UserId actorId
) {}
```

Conversion mapper:

```java
public final class BookFormMapper {
    private BookFormMapper() {}

    public static CreateBookCommand toCreateCommand(
            BookForm form, UserId actorId) {
        return new CreateBookCommand(
                form.isbn().trim(),
                form.title().trim(),
                form.authorName().trim(),
                new PublisherId(form.publisherId()),
                new GenreId(form.genreId()),
                form.publicationDate(),
                form.description(),
                actorId);
    }

    public static UpdateBookCommand toUpdateCommand(
            BookForm form, UserId actorId) {
        return new UpdateBookCommand(
                form.isbn().trim(),
                form.title().trim(),
                form.authorName().trim(),
                new PublisherId(form.publisherId()),
                new GenreId(form.genreId()),
                form.publicationDate(),
                form.description(),
                actorId);
    }
}
```

In a real Controller, pass `actorId` into the mapper or construct the command in the handler after retrieving the current user. Do not read `actorId` from the form. If ISBN or title normalization is domain-critical, a Domain Value Object/Factory should enforce that rule; the mapper should only perform boundary conversion.

## 12. Application Service Creating and Updating Books

The Application Service orchestrates the use case. It loads authoritative publisher and genre records, verifies permissions, and creates/updates the Domain Model.

```java
@Service
class BookApplicationService {

    private final BookRepository books;
    private final PublisherRepository publishers;
    private final GenreRepository genres;
    private final BookPermissionPolicy permissions;

    BookApplicationService(
            BookRepository books,
            PublisherRepository publishers,
            GenreRepository genres,
            BookPermissionPolicy permissions) {
        this.books = books;
        this.publishers = publishers;
        this.genres = genres;
        this.permissions = permissions;
    }

    @Transactional
    public BookId create(CreateBookCommand command) {
        permissions.checkCanCreate(command.actorId());

        Publisher publisher = publishers.findActiveById(command.publisherId())
                .orElseThrow(PublisherNotAvailableException::new);
        Genre genre = genres.findActiveById(command.genreId())
                .orElseThrow(GenreNotAvailableException::new);

        Book book = Book.create(
                new ISBN(command.isbn()),
                command.title(),
                command.authorName(),
                publisher.id(),
                genre.id(),
                command.publicationDate(),
                command.description());

        return books.save(book).id();
    }
}
```

This is a skeleton example; the ID types, factories, repositories, and policies need to be defined. Duplicate ISBN checks must be protected by queries and an appropriate unique constraint in the database to handle concurrent requests. Checking at the form alone is insufficient to guarantee uniqueness.

For updates, the application service needs to load the existing `Book`, check edit permissions, verify that publisher/genre are still valid, and invoke the update behavior on the Model. Do not construct a new entity from the form and overwrite the entire state, as that can lose `status`, metadata, or system-managed fields.

## 13. Query Service Preparing Presentation Data

The Query Service can return different data shapes for list, detail, and edit form views.

```java
public interface BookQueryService {
    BookListViewModel search(BookSearchCriteria criteria);
    BookDetailViewModel getDetail(BookId id, UserId viewer);
    BookEditData getForEdit(BookId id, UserId editor);
}
```

For example:

- `search()` returns concise book rows, genre names, display statuses, and pagination.
- `getDetail()` returns detailed data along with permission-based action visibility flags.
- `getForEdit()` returns editable fields without returning internal fields that do not belong on the form.

Queries can use projections to load only necessary columns. For the list page, there is no need to load the entire entity graph if only title, author, and genre are displayed. For the detail page, description and publisher can be loaded as well.

### Where Should Display Data Be Formatted?

Dates, currencies, or status labels can be formatted in a presentation mapper/formatter. The Domain keeps meaningful types such as `LocalDate`, `Money`, and `BookStatus`; the ViewModel can provide `publicationDateText` or `statusLabel`. Do not store formatted date strings as business data because locales and display formats can change.

## 14. Organizing Templates for List, Details, and Form

A template structure might look like this:

```text
templates/
└── books/
    ├── list.html
    ├── detail.html
    ├── form.html
    └── fragments/
        ├── form-fields.html
        └── messages.html
```

`list.html` uses `BookListViewModel`; `detail.html` uses `BookDetailViewModel`; `form.html` uses the Form Object along with option data. Fragments can reuse ISBN, title, and author inputs or message displays.

Do not place all data selection logic into templates. Templates can iterate over lists, perform simple conditional rendering, and handle presentation formatting, but queries, authorization, and business rules must be handled beforehand on the server.

## 15. Complete Book Creation Flow

```mermaid
sequenceDiagram
    actor User as User
    participant Browser
    participant Controller as BookController
    participant FormData as BookFormDataService
    participant App as BookApplicationService
    participant Repo as Repositories
    participant DB as Database

    User->>Browser: Open Add Book
    Browser->>Controller: GET /books/new
    Controller->>FormData: Get publisher/genre options
    FormData->>Repo: Read selection data
    Repo->>DB: SELECT options
    DB-->>Repo: Option lists
    Repo-->>FormData: Option data
    FormData-->>Controller: Publishers + Genres
    Controller-->>Browser: Render books/form
    User->>Browser: Fill and submit form
    Browser->>Controller: POST /books
    Controller->>Controller: Bind BookForm and validate
    alt Validation error
        Controller->>FormData: Reload option data
        Controller-->>Browser: Re-render form with errors
    else Valid
        Controller->>App: create(CreateBookCommand)
        App->>Repo: Verify publisher, genre and save Book
        Repo->>DB: SELECT/INSERT
        DB-->>Repo: Result
        Repo-->>App: BookId
        App-->>Controller: BookId
        Controller-->>Browser: Redirect /books/{id}
    end
```

The diagram focuses on data and responsibilities. In a real application, transactions, permission checks, duplicate ISBN errors, and concurrency must be fully handled in the application/data layers.

## 16. Common Mistakes When Designing Views and Data

### Using One Book Entity for Form, View, and Database

Forms may accept internal fields; Views may expose persistence relationships; schema changes can break the UI contract. Separate the Form Object and ViewModel when responsibilities differ.

### Views Querying or Calling Repositories Directly

Templates become coupled to the database and can cause N+1 queries. Prepare data before rendering.

### Forms Accepting `status`, `createdBy`, or `ownerId`

Clients can tamper with those fields. Accept only allowed input and obtain system-managed values from authoritative sources.

### Failing to Reload Options When Form Has Errors

Dropdowns become empty after validation fails. Reload publishers/genres before re-rendering the form.

### Using Display Names Instead of IDs in Forms

Two genres can have the same name; names can change. Use a stable ID as the option value and the name as the label, then verify the ID on the server.

### Using the Same ViewModel for List and Detail

The list loads too much data; details lack information or require extra queries in the View. Create projections tailored to each View's needs.

### Using the `canEdit` Flag as a Security Mechanism

Hiding an edit button does not prevent direct requests. Use cases must still verify permissions.

### Putting All Logic into the Controller or Mapper

The Controller only coordinates; mappers convert representations. Rules for creating, editing, activating, or archiving books belong in application/domain.

## 17. Testing Data for Each View

Tests should verify both provided data and disallowed data.

| Scope | What to Verify | Example |
|---|---|---|
| Book List Query | Fetches only fields needed for list | Has title, author, genre; avoids loading long description if unneeded |
| Book Detail Query | Contains complete detail data | Publisher name and publication date are accurate |
| Form GET | Has empty/initial Form Object and options | Dropdown has valid genres/publishers |
| Valid Form POST | Binds fields properly and calls use case | ISBN, title, publisherId are passed accurately |
| Invalid Form POST | Preserves valid input and field errors | Title remains intact, ISBN error is shown |
| Mass assignment | Ignores/rejects out-of-contract fields | `status=ARCHIVED` cannot be submitted via create form |
| Authorization | View and use case enforce permissions | Unauthorized user cannot edit even via direct URL |
| Response mapper | Returns only allowed data | No `createdBy` or internal information exposed |

### Example Controller Test with MockMvc

```java
@WebMvcTest(BookController.class)
class BookControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    BookQueryService queries;

    @MockitoBean
    BookApplicationService books;

    @MockitoBean
    BookFormDataService formData;

    @MockitoBean
    CurrentUser currentUser;

    @Test
    @WithMockUser
    void newBookPageProvidesEmptyFormAndOptions() throws Exception {
        given(formData.publisherOptions()).willReturn(List.of());
        given(formData.genreOptions()).willReturn(List.of());

        mockMvc.perform(get("/books/new"))
                .andExpect(status().isOk())
                .andExpect(view().name("books/form"))
                .andExpect(model().attributeExists("form", "publishers", "genres"));
    }

    @Test
    @WithMockUser
    void invalidFormIsRenderedAgainWithOptions() throws Exception {
        given(formData.publisherOptions()).willReturn(List.of());
        given(formData.genreOptions()).willReturn(List.of());

        mockMvc.perform(post("/books")
                        .with(csrf())
                        .param("isbn", "")
                        .param("title", "")
                        .param("authorName", ""))
                .andExpect(status().isOk())
                .andExpect(view().name("books/form"))
                .andExpect(model().attributeHasFieldErrors("form", "isbn", "title"))
                .andExpect(model().attributeExists("publishers", "genres"));

        then(books).shouldHaveNoInteractions();
    }
}
```

The example assumes Spring Security is enabled and CSRF applies to POST forms. Beans are mocked to focus on Controller behavior; use case and repository tests must be implemented separately. `@MockitoBean` is available in newer Spring versions; for older projects, use the mock bean annotation of the version in use.

### Testing Mappers

Mapper tests should verify:

- `BookStatus.ACTIVE` is converted to the right localized label.
- `LocalDate` is formatted according to display conventions.
- IDs are preserved accurately in links or option values.
- Sensitive/internal fields do not appear in public ViewModels.
- The `canEdit` flag is computed from verified permissions, while the use case still re-checks on execution.

## 18. Process for Designing Views and Data for a New Feature

When adding a book management screen or similar feature, follow this sequence:

1. **Identify user tasks:** viewing list, viewing details, creating, editing, or changing status?
2. **List Views:** which screen or response does each task need?
3. **List display fields:** what data does the View actually need?
4. **List input fields:** which values is the client permitted to submit?
5. **Distinguish system-managed data:** ID, owner, status, timestamps, and audit fields.
6. **Design Form Object:** data types, limits, validation, and nested inputs.
7. **Identify auxiliary data:** option lists, filters, lookups, and defaults.
8. **Design ViewModel:** display data, labels, pagination, and action visibility.
9. **Create use cases:** commands/queries and corresponding business rules.
10. **Choose query/persistence:** appropriate projections, avoid over-fetching, and protect concurrency.
11. **Handle errors and security:** preserve forms safely, check permissions, do not trust client IDs.
12. **Write tests:** verify inputs, outputs, forbidden fields, and each View state.

## 19. Pre-Completion Checklist

- [ ] Views are identified based on user tasks.
- [ ] Each View has a clear list of data to display.
- [ ] Form Objects contain only fields the user is allowed to enter.
- [ ] System fields such as ID, status, owner, and timestamps are not arbitrarily bound.
- [ ] Auxiliary data for dropdowns/filters is fully loaded.
- [ ] Form values are safely preserved when validation fails.
- [ ] ViewModels do not expose entity graphs or internal data.
- [ ] Queries load only the data needed for the View.
- [ ] Controllers contain no business rules or direct persistence queries.
- [ ] Use cases verify permissions and authoritative data.
- [ ] Templates only render prepared data.
- [ ] Tests cover successful Views, form errors, mass assignment, and access permissions.

## Conclusion

In the book management example, Views must be identified by task: list, details, create, and edit. Each View has distinct data needs. `Book` represents domain data; `BookForm` accepts user-permitted input data; auxiliary data supplies form options; `BookListViewModel`, `BookDetailViewModel`, and `BookFormPageViewModel` prepare data for presentation.

The Controller receives requests, binds and validates the Form Object, reloads options on error, converts input into a Command, and invokes the Application Service. The use case checks permissions, loads authoritative publisher/genre records, and updates the Domain Model; the Query Service prepares appropriate projections; and the View only renders supplied data. Separating these data groups prevents mass assignment, reduces redundant queries, keeps UI contracts clear, and makes the MVC application easier to test and maintain.
