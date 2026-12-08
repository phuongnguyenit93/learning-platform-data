# Form Submission, Validation, and Error Reporting Flow

In a book management MVC application, forms are where users enter details such as title, author, ISBN, publication date, and category. When clicking **Save**, the browser sends data to the Controller. The Controller receives the request, validates data against the input contract, invokes a use case to enforce business rules, and selects the returned result. If data is not yet valid, the View re-displays the form along with specific errors; if saving succeeds, the application redirects the user to the book details or list page.

This flow clearly demonstrates the roles of the three MVC components:

- **Model:** protects book business rules, such as valid ISBN, active category, or disallowing duplicate ISBNs.
- **View:** renders input fields, user-submitted values, and error messages.
- **Controller:** receives the form, coordinates web-boundary validation, calls the use case, and maps the result to a View or redirect.

An important point is that "data validation" is not just one thing. Invalid date format, missing title, an already existing ISBN, and a disconnected database are distinct situations. Distinguishing them helps report accurate messages to users and keeps rules in the right layers.

## Overall Flow When Submitting a Form

Suppose a user opens the add-book page, fills in details, and submits `POST /books`:

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Security as Spring Security
    participant Dispatcher as DispatcherServlet
    participant Controller as BookController
    participant Validator as Binding / Bean Validation
    participant UseCase as CreateBookService
    participant Model as Book Domain Model
    participant Repo as BookRepository
    participant DB as Database
    participant View as Thymeleaf View

    User->>Browser: Open /books/new
    Browser->>Security: GET /books/new
    Security->>Dispatcher: Valid request
    Dispatcher->>Controller: newForm()
    Controller-->>Browser: Form HTML
    User->>Browser: Enter data and click Save
    Browser->>Security: POST /books + CSRF token
    Security->>Dispatcher: Security-checked request
    Dispatcher->>Validator: Bind request and validate input
    Validator-->>Controller: Form object + BindingResult
    alt Binding or validation error
        Controller->>View: Reload reference data and return form
        View-->>Browser: HTML with values and errors
    else Valid input
        Controller->>UseCase: CreateBookCommand
        UseCase->>Repo: Check ISBN and save book
        Repo->>DB: Query / INSERT
        DB-->>Repo: Result
        Repo-->>UseCase: Saved book
        UseCase-->>Controller: BookId
        Controller-->>Browser: Redirect to detail page
        Browser->>Dispatcher: GET /books/{id}
        Dispatcher->>Controller: detail(id)
        Controller-->>Browser: Book details page
    end
```

The flow above describes a synchronous form submission. If the application uses JavaScript and a JSON API, the business steps are similar, but errors are returned as JSON responses instead of re-rendering a template.

## Distinguishing Validation Layers

A create-book request can encounter several kinds of errors. Do not lump all of them into one generic message or let the View decide on its own whether data is valid.

| Check Type | Book Management Example | Appropriate Layer | Response Behavior |
|---|---|---|---|
| Binding / type conversion | `publishedOn=abc` cannot be parsed as a date | Spring MVC data binding | Error attached to the form field |
| Input validation | Blank title, ISBN too long, missing category | Form DTO and Bean Validation | Return the form, highlighting invalid fields |
| Business rules | ISBN already used by another book, category discontinued | Application Service and Domain Model | Coded business error, attachable to a field or form |
| Technical errors | Database timeout, connection pool exhausted | Persistence adapter / exception handler | Generic error page or response, logged server-side |
| Security errors | Unauthenticated, missing permission, or invalid CSRF token | Spring Security | Redirect to login or return 401/403 per context |

Binding and Bean Validation verify the shape and format of input data. Business rules verify whether the action is allowed in the current state. Technical errors indicate the application cannot complete due to infrastructure or unexpected faults. These groups require different logging and handling.

## Designing the Book Form Contract

Do not bind requests directly into a JPA entity or domain aggregate. Create a form object containing only the fields users are allowed to enter. This prevents users from injecting fields such as `createdBy`, `ownerId`, `status`, `version`, or `approved` to alter internal state.

Example add-book form:

```java
public class BookForm {
    @NotBlank(message = "Title is required")
    @Size(max = 200, message = "Title must not exceed 200 characters")
    private String title;

    @NotBlank(message = "Author name is required")
    @Size(max = 120, message = "Author name must not exceed 120 characters")
    private String author;

    @NotBlank(message = "ISBN is required")
    @Size(max = 17, message = "ISBN must not exceed 17 characters")
    @Pattern(regexp = "[0-9Xx -]+", message = "ISBN may only contain digits, spaces, hyphens, or X")
    private String isbn;

    @NotNull(message = "Publication date is required")
    @PastOrPresent(message = "Publication date cannot be in the future")
    private LocalDate publishedOn;

    @NotNull(message = "Please select a category")
    private Long categoryId;

    // Getters and setters following JavaBean conventions.
}
```

This example uses Jakarta Bean Validation in Spring Boot 3. In Spring Boot 2, the validation package is typically `javax.validation` instead of `jakarta.validation`. Annotations must be imported from the corresponding validation package.

`@Pattern` here only checks the character set and does not prove the ISBN has a valid checksum. If the application needs to verify ISBN-10/ISBN-13, create a value object or dedicated validator that normalizes and checks the checksum. Never claim a simple regex fully validates an ISBN.

### Why Use a Form DTO?

- Accepts only allowed input fields.
- Allows form-context validation.
- Prevents clients from directly updating IDs, permissions, status, or internal metadata.
- Allows form structure to differ from domain entities and database schemas.
- Easy to test binding and validation without persistence.

When editing a book, you can use a dedicated `EditBookForm` or extend a shared form if the two flows truly share the same contract. The ID field should come from the path (`/books/{id}/edit`) or a verified resource lookup; do not trust a hidden ID in the form to determine ownership.

## Opening the Form with GET

The Controller handling `GET /books/new` creates an empty form object and loads reference data needed by the View, such as the list of active categories.

```java
@Controller
@RequestMapping("/books")
public class BookController {
    private final CreateBookUseCase createBook;
    private final ListActiveCategoriesQuery listCategories;

    public BookController(
            CreateBookUseCase createBook,
            ListActiveCategoriesQuery listCategories) {
        this.createBook = createBook;
        this.listCategories = listCategories;
    }

    @GetMapping("/new")
    public String newForm(Model model) {
        model.addAttribute("bookForm", new BookForm());
        addCategoryOptions(model);
        return "books/form";
    }

    private void addCategoryOptions(Model model) {
        model.addAttribute("categories", listCategories.handle());
    }
}
```

The View receives `bookForm` and `categories`. The Controller does not write SQL queries itself; the query service fetches the category list. If categories depend on permissions or tenant, the query must receive the verified actor/tenant context.

## Submitting the Form with POST

When the user submits the form, Spring MVC binds request parameters into `BookForm`, then runs Bean Validation requested by `@Valid`. `BindingResult` holds binding and validation errors. The `BindingResult` parameter must be placed immediately after the validated object so Spring attaches results to that form.

```java
@PostMapping
public String create(
        @Valid @ModelAttribute("bookForm") BookForm form,
        BindingResult bindingResult,
        Model model,
        RedirectAttributes redirectAttributes) {

    if (bindingResult.hasErrors()) {
        addCategoryOptions(model);
        return "books/form";
    }

    try {
        BookId id = createBook.handle(new CreateBookCommand(
                form.getTitle(),
                form.getAuthor(),
                form.getIsbn(),
                form.getPublishedOn(),
                form.getCategoryId()));

        redirectAttributes.addFlashAttribute(
                "successMessage", "Book added successfully.");
        return "redirect:/books/" + id.value();
    } catch (DuplicateIsbnException ex) {
        bindingResult.rejectValue(
                "isbn", "book.isbn.duplicate", "This ISBN is already in use.");
        addCategoryOptions(model);
        return "books/form";
    }
}
```

This is a condensed example; types like `BookId`, commands, use cases, and exceptions must be defined in the application. In a real project, a mapper can convert `BookForm` into a command instead of constructing the command directly in the Controller.

The processing flow has three outcomes:

1. **Binding/validation failed:** do not invoke the use case; reload reference data and render `books/form`.
2. **Business rule rejected:** map a coded error such as `DUPLICATE_ISBN` into a field error or global error, then re-render the form.
3. **Success:** save the book, add a notice to flash scope, and redirect to the detail page.

Do not catch a broad `RuntimeException` and turn every error into an ISBN error. Catch only known business exceptions with explicit mappings. Database or unexpected errors should flow to a centralized exception handler to log and return a safe response.

## Why Must Reference Data Be Reloaded on Error?

When a form has a category dropdown, the initial GET added `categories` to the model. However, an invalid POST is a brand new request. Model attributes from the GET request do not persist automatically into the POST request. If the Controller returns the template without reloading `categories`, the dropdown will be empty or the template may fail.

Every branch returning `books/form` must provide all data the template requires:

- list of selectable categories;
- defaults or dependent selections;
- the form object holding bound values;
- `BindingResult` holding errors;
- additional presentation data such as ISBN hints if any.

Do not create a new form object when validation fails, as that wipes out the data the user just entered. Keep the bound object and only add the needed reference data.

## Displaying the Form and Errors in Thymeleaf

The template must bind HTML fields to `BookForm` properties and show errors right next to the relevant field.

```html
<form th:action="@{/books}" th:object="${bookForm}" method="post">
  <div>
    <label for="title">Title</label>
    <input id="title" type="text" th:field="*{title}" />
    <p class="field-error" th:if="${#fields.hasErrors('title')}"
       th:errors="*{title}"></p>
  </div>

  <div>
    <label for="author">Author</label>
    <input id="author" type="text" th:field="*{author}" />
    <p class="field-error" th:if="${#fields.hasErrors('author')}"
       th:errors="*{author}"></p>
  </div>

  <div>
    <label for="isbn">ISBN</label>
    <input id="isbn" type="text" th:field="*{isbn}" />
    <p class="field-error" th:if="${#fields.hasErrors('isbn')}"
       th:errors="*{isbn}"></p>
  </div>

  <div>
    <label for="publishedOn">Publication date</label>
    <input id="publishedOn" type="date" th:field="*{publishedOn}" />
    <p class="field-error" th:if="${#fields.hasErrors('publishedOn')}"
       th:errors="*{publishedOn}"></p>
  </div>

  <div>
    <label for="categoryId">Category</label>
    <select id="categoryId" th:field="*{categoryId}">
      <option value="">-- Select category --</option>
      <option th:each="category : ${categories}"
              th:value="${category.id}"
              th:text="${category.name}"></option>
    </select>
    <p class="field-error" th:if="${#fields.hasErrors('categoryId')}"
       th:errors="*{categoryId}"></p>
  </div>

  <p class="form-error" th:if="${#fields.hasGlobalErrors()}"
     th:each="error : ${#fields.globalErrors()}"
     th:text="${error}"></p>

  <button type="submit">Save Book</button>
  <a th:href="@{/books}">Cancel</a>
</form>
```

The example assumes Spring Security and Thymeleaf are integrated via `RequestDataValueProcessor`, so `th:action` on POST forms automatically injects a hidden CSRF token. If the application configuration lacks this integration, add a hidden field using the `_csrf` request attribute per your actual setup. Use only one mechanism to avoid generating duplicate token fields in the same form.

`th:field` keeps inputs bound to the form object. `th:errors` renders property errors. `#fields.hasGlobalErrors()` displays errors not tied to a single field, such as a book intake date conflicting with collection status. Use `th:text` to render messages as escaped text; never render user errors as raw HTML.

### Preserving User-Entered Values

When binding and validation fail, Spring MVC keeps bound values in the model and `BindingResult`. Thymeleaf with `th:field` re-displays those values. Users do not have to re-enter the entire form because of one invalid field.

Some fields may require special handling. If sensitive data such as a password appears in a form, it should not be pre-filled again after an error. In a book management form, title, author, and ISBN can normally be preserved; if internal notes or restricted data exist, apply an appropriate display policy.

## Binding Errors vs. Validation Errors

Binding happens when Spring converts request parameters into Java types. For example, `publishedOn=not-a-date` cannot be converted to `LocalDate`; `categoryId=abc` cannot be converted to `Long`. These are type-conversion errors, not `@NotNull` or `@PastOrPresent` errors.

Bean Validation runs after binding creates the object. For example, an empty `title` binds successfully as an empty string but violates `@NotBlank`. A syntactically valid `publishedOn` in the future violates `@PastOrPresent`.

| Request Value | Binding | Bean Validation |
|---|---|---|
| `title=` | Succeeds as empty string | `@NotBlank` fails |
| `title=` with value longer than 200 chars | Succeeds as string | `@Size` fails |
| `publishedOn=abc` | Type conversion fails | Cannot be validated as a bound date |
| `publishedOn=2035-01-01` | Succeeds as `LocalDate` | `@PastOrPresent` fails if current date is earlier |
| `categoryId=abc` | Type conversion fails | Cannot be validated as a bound `Long` |
| `categoryId=` | Typically binds as null | `@NotNull` fails |

For binding errors, Spring typically records a field error in `BindingResult`; the template can display it using `th:errors` just like validation errors. Messages can be customized via `MessageSource` to make them friendlier instead of exposing default type-conversion errors.

## Business Validation: Duplicate ISBN

An ISBN may be formatted correctly yet already be used by another book. This is not a form syntax error; it is a business rule about uniqueness.

The Application Service should check this rule before saving:

```java
public record CreateBookCommand(
        String title,
        String author,
        String isbn,
        LocalDate publishedOn,
        Long categoryId) {
}
```

```java
public interface BookRepository {
    boolean existsByIsbn(Isbn isbn);
    Book save(Book book);
}
```

```java
@Service
public class CreateBookService implements CreateBookUseCase {
    private final BookRepository books;
    private final CategoryRepository categories;

    public CreateBookService(
            BookRepository books,
            CategoryRepository categories) {
        this.books = books;
        this.categories = categories;
    }

    @Transactional
    @Override
    public BookId handle(CreateBookCommand command) {
        Isbn isbn = Isbn.parse(command.isbn());

        if (books.existsByIsbn(isbn)) {
            throw new DuplicateIsbnException(isbn);
        }

        Category category = categories.findActiveById(command.categoryId())
                .orElseThrow(InactiveCategoryException::new);

        Book book = Book.create(
                command.title(),
                command.author(),
                isbn,
                command.publishedOn(),
                category.id());

        return books.save(book).id();
    }
}
```

The example assumes `Isbn.parse()` normalizes and verifies the ISBN, `CategoryRepository` returns only active categories, and `Book.create()` protects book invariants. Type and method names must match the application's domain model.

### Why Must It Also Be Checked at the Database?

Checking `existsByIsbn()` before inserting helps return a friendly error. However, two concurrent requests can both see "does not exist" and both insert. To guarantee uniqueness, the database needs a unique constraint/index on the normalized ISBN value. The persistence adapter or an error-handling layer at the transaction boundary must identify the specific constraint and translate it into `DuplicateIsbnException` or the corresponding business result; do not treat every `DataIntegrityViolationException` as an ISBN error because other constraints mean different things.

With JPA, unique constraint errors may surface only at flush or commit time. If you want to catch and map it directly inside the use case, the adapter can flush intentionally and translate the exact constraint at that point. If the error only surfaces at transaction commit after the service method returns, catching inside that method is too late; map it at an outer boundary outside the transaction or let the exception handler process it per the web contract. `existsByIsbn()` remains useful for early feedback, not a replacement for the constraint.

Application checks and database constraints play complementary roles:

- the application check provides early, clear feedback;
- the database constraint protects the invariant against race conditions and all write paths.

Do not rely on disabling the submit button or JavaScript checks to guarantee ISBN uniqueness.

## Mapping Business Errors to Form Errors

The Controller knows which errors can be shown next to which fields. For example, `DuplicateIsbnException` maps to the `isbn` field; `InactiveCategoryException` can attach to `categoryId` or a form-wide error; a conflict not tied to a specific field can use `reject()`.

```java
catch (DuplicateIsbnException ex) {
    bindingResult.rejectValue(
            "isbn", "book.isbn.duplicate", "This ISBN is already in use.");
    addCategoryOptions(model);
    return "books/form";
}
```

`rejectValue()` adds an error to the property's `BindingResult`. When the View uses `th:errors="*{isbn}"`, the error appears next to the ISBN field. Do not expose raw technical exception messages in the UI; use controlled error codes and public messages.

If using `MessageSource`, error codes such as `book.isbn.duplicate` can be mapped to localized messages:

```properties
book.isbn.duplicate=This ISBN is already in use.
book.title.required=Title is required.
book.category.inactive=Category is no longer active.
```

When localization is needed, use stable message codes so Controllers/validators do not hard-code strings per locale. Specific Bean Validation/Spring code resolution orders can include object name, field, and constraint; check message resolution in your project configuration.

## Global Form Errors vs. Field Errors

Not every error belongs to a single input:

- **Field error:** duplicate ISBN, missing title, invalid publication date.
- **Object/global error:** two fields conflict, such as a release date before the manuscript completion date per internal rules.
- **Business conflict:** the book was updated by someone else or the category was just locked.
- **Technical error:** database unavailable or mapping failure.

For errors involving multiple fields, use a class-level validator or `bindingResult.reject()` to add a global error. Do not attach a general error to an unrelated field merely to make it appear in a prominent spot.

If a form has multiple steps, errors may belong to a specific step. Preserve step state and display only that step's fields, while still verifying all data on the server before final saving.

## Post/Redirect/Get After Successful Save

After a successful POST, the Controller typically redirects to a GET page. This is the Post/Redirect/Get (PRG) pattern:

```text
POST /books
    -> create book and commit transaction
    -> redirect:/books/42
GET /books/42
    -> load book details
    -> render books/detail
```

PRG ensures that when the user refreshes the result page, the browser reloads GET instead of prompting to re-submit POST. Success notices can be stored via flash attributes so they appear only on the next request:

```java
redirectAttributes.addFlashAttribute(
        "successMessage", "Book added successfully.");
return "redirect:/books/" + id.value();
```

PRG does not prevent two near-simultaneous submissions when a user double-clicks or the network retries a request. For operations needing idempotency, use request tokens/idempotency keys, unique constraint checks, or use case designs that prevent duplicate creation.

## When to Re-Render the Form vs. Redirect?

| POST Outcome | Typical Behavior | Reason |
|---|---|---|
| Binding/validation error | Re-render form in the same request | Need to preserve `BindingResult` and entered data |
| Form-related business rejection | Re-render form with field/global errors | User needs to fix data or re-select options |
| Success | Redirect via PRG | Prevent refresh from re-submitting POST |
| Unrecoverable technical error | Forward to error handler/page | Do not pretend the failure is caused by user input |
| Unauthenticated | Redirect to login or 401 | Handle per security configuration |
| Unauthorized | 403 or access denied page | Do not leak unauthorized data |

For REST APIs, validation errors typically return 400 or 422 per the API contract; business conflicts can return 409. Do not apply a "redirect on every error" rule to JSON APIs.

## Centralized Technical Error Handling

The Controller should not catch every exception and re-render the form as if the user made an input mistake. For example, a database timeout is not an error in the ISBN field. Let technical errors flow to a centralized handler, log with a trace/correlation ID, and return a safe error page.

```java
@ControllerAdvice
public class BookWebExceptionHandler {

    @ExceptionHandler(BookStorageUnavailableException.class)
    public String handleStorageUnavailable(
            Model model, HttpServletResponse response) {
        response.setStatus(HttpStatus.SERVICE_UNAVAILABLE.value());
        model.addAttribute(
                "message", "Storage service is temporarily unavailable. Please try again later.");
        return "errors/service-unavailable";
    }
}
```

Illustrative SSR example; APIs can use `@RestControllerAdvice` and `ProblemDetail`. Handlers should log exceptions server-side using the configured logger/observability setup. Never return stack traces, SQL, internal hostnames, or credentials to users.

Do not catch broad `Exception` in the Controller just to keep users on the form. If a technical error occurs after transaction rollback, the form can be re-provided via an error page or explicit retry flow; clearly distinguish it from validation errors so users do not waste time editing valid data.

## Edit Book Form

The edit flow is similar to creation, except it must load current data and verify permissions on the resource.

### GET Edit Form

```java
@GetMapping("/{id}/edit")
public String editForm(
        @PathVariable long id,
        @AuthenticationPrincipal AppPrincipal principal,
        Model model) {
    BookEditView book = getBookForEdit.handle(new BookId(id), principal.userId());
    model.addAttribute("bookForm", BookForm.from(book));
    addCategoryOptions(model);
    return "books/edit-form";
}
```

The query/use case must verify that the user has permission to edit the book. Do not merely load the book by ID and assume the user is permitted to edit simply because they knew the URL.

### POST Edit Form

```java
@PostMapping("/{id}")
public String update(
        @PathVariable long id,
        @Valid @ModelAttribute("bookForm") BookForm form,
        BindingResult bindingResult,
        @AuthenticationPrincipal AppPrincipal principal,
        Model model,
        RedirectAttributes redirectAttributes) {

    if (bindingResult.hasErrors()) {
        addCategoryOptions(model);
        return "books/edit-form";
    }

    try {
        updateBook.handle(new UpdateBookCommand(
                new BookId(id), principal.userId(), form.getTitle(),
                form.getAuthor(), form.getIsbn(), form.getPublishedOn(),
                form.getCategoryId()));
        redirectAttributes.addFlashAttribute("successMessage", "Book updated.");
        return "redirect:/books/" + id;
    } catch (DuplicateIsbnException ex) {
        bindingResult.rejectValue(
                "isbn", "book.isbn.duplicate", "This ISBN is already in use.");
        addCategoryOptions(model);
        return "books/edit-form";
    }
}
```

In update, duplicate ISBN checks must exclude the record currently being edited. For example, the repository can provide `existsByIsbnAndIdNot(isbn, bookId)`. The use case must still verify permissions, book status, and current version.

### Detecting Concurrent Updates

If two users open the edit form for the same book simultaneously, the second may overwrite the first's changes. With JPA, `@Version` can detect optimistic locking conflicts. The form can carry the loaded version; the use case checks the version on update. On conflict, the application should prompt the user to reload or compare changes rather than silently overwriting.

Do not trust a hidden version field as a security mechanism. It is solely data for detecting stale updates; the server must still check permissions and operation validity.

## Form Submission Security

HTML forms are an untrusted input boundary. Fundamental principles:

- use POST/PUT/PATCH for data-modifying operations; do not use GET to save books;
- enable CSRF protection when authentication relies on cookies/sessions;
- authenticate identity and authorize per resource on the server;
- use an allowlisted Form DTO instead of binding directly to entities;
- do not accept `createdBy`, `ownerId`, `tenantId`, or moderation status from clients when the server must decide them;
- escape content when rendering back into templates;
- limit request length and size;
- do not write sensitive data to logs;
- protect endpoints against duplicate submissions when idempotency is required.

Validation does not replace authorization. A `categoryId` may be a valid number, yet the user may lack permission to assign a book to a category belonging to another tenant. The use case must check access scope, and category dropdown queries must supply only options the user is allowed to use.

## User Experience for Error Reporting

A good form does not just say "Invalid data". Messages should help the user understand:

- which field needs fixing;
- which condition was not met;
- how to fix it or alternative choices;
- whether entered data has been preserved;
- whether the operation was partially saved or not.

Examples:

| Less Helpful Message | Clearer Message |
|---|---|
| An error occurred | This ISBN is already used by another book. |
| Invalid input | Publication date cannot be in the future. |
| Save failed | Could not save book because the service is temporarily unavailable. Please try again later. |
| Category error | This category is no longer active. Please select another category. |

Do not include sensitive details or another user's data in messages. For instance, on a duplicate ISBN, do not unnecessarily reveal the title or owner of the existing record.

### Accessibility for Form Errors

- Every input has a `label` associated via `for`/`id`.
- Errors are shown as text, not solely via border color.
- Add `aria-invalid="true"` to invalid fields and `aria-describedby` pointing to the error message element.
- After re-rendering a failed form, consider moving focus to the error summary or the first invalid field.
- Global notices should be placed predictably without causing redundant screen-reader announcements.
- Keep logical tab order and do not use placeholders as substitutes for labels.

ISBN field example:

```html
<label for="isbn">ISBN</label>
<input id="isbn" type="text" th:field="*{isbn}"
       th:attr="aria-invalid=${#fields.hasErrors('isbn')}"
       aria-describedby="isbn-error" />
<p id="isbn-error" role="alert"
   th:if="${#fields.hasErrors('isbn')}"
   th:errors="*{isbn}"></p>
```

For full-page reloads, an error summary can be placed at the top of the form with links to the corresponding inputs. Test with keyboard navigation and screen readers to verify announcements work properly.

## Forms Submitted via JavaScript and JSON APIs

If the UI is an SPA, the client can send JSON to an API endpoint. Business boundaries stay the same: the API Controller accepts a DTO, Bean Validation checks input, the use case enforces rules, and the repository persists data.

Example request:

```json
{
  "title": "Software Design",
  "author": "Nguyen An",
  "isbn": "978-604-1-23456-7",
  "publishedOn": "2025-06-01",
  "categoryId": 3
}
```

Validation error responses can use a stable error structure:

```json
{
  "type": "about:blank",
  "title": "Invalid data",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "title",
      "code": "NotBlank",
      "message": "Title is required."
    }
  ]
}
```

For business conflicts such as duplicate ISBN, the API can return 409 with code `BOOK_ISBN_DUPLICATE`. The client maps the error code to the ISBN field. For technical errors, return 5xx per contract with a generic message; never return stack traces.

Client-side validation improves UX, but the server must still re-validate all data. Never trust button states, form states, or values already checked by JavaScript.

## Testing the Form Flow

Tests should cover both valid requests and error branches. They can be divided by boundary:

| Test Level | Coverage | Example |
|---|---|---|
| Form DTO unit test | Annotations or custom validators | Blank title rejected; future date invalid |
| Domain unit test | Domain rules | Bad ISBN checksum or disallowed book state |
| Application service unit test | Orchestration and business rules | Duplicate ISBN rejected; inactive category disallowed |
| Controller/MockMvc test | Binding, validation, View, and redirect | Invalid POST returns `books/form`; valid POST redirects |
| Repository integration test | Constraints and queries | Unique ISBN works under two concurrent inserts |
| Browser E2E test | Real form experience | Values preserved, errors displayed properly, PRG works |

### Testing Validation with MockMvc

Example submitting a blank title:

```java
mockMvc.perform(post("/books")
        .with(user(appPrincipal))
        .with(csrf())
        .param("title", "")
        .param("author", "Nguyen An")
        .param("isbn", "978-604-1-23456-7")
        .param("publishedOn", "2025-06-01")
        .param("categoryId", "3"))
    .andExpect(status().isOk())
    .andExpect(view().name("books/form"))
    .andExpect(model().attributeHasFieldErrors("bookForm", "title"));

verifyNoInteractions(createBook);
```

The example requires Spring Security test support, an appropriate principal, and MockMvc configuration. `verifyNoInteractions` confirms the use case is not called when validation errors are caught at the web boundary.

### Testing Business Rejection

Stub the use case to throw `DuplicateIsbnException`, submit a syntactically valid form, and verify:

- the returned View is `books/form`;
- `BindingResult` has a field error on `isbn`;
- reference data such as `categories` is still present;
- user-entered field values are preserved;
- no successful redirect occurs.

### Testing Success and PRG

For a valid request:

- verify the use case receives the right command;
- response is a redirect to `/books/{id}`;
- flash message has the expected content;
- GET on the detail page after redirect loads the saved data.

Controller tests can mock the use case to focus on protocol behavior; integration tests must verify actual persistence and constraints.

### Testing Binding Errors

Send `publishedOn=abc` or `categoryId=xyz` and verify the Controller returns the form with the corresponding error. This test ensures type-conversion errors are handled explicitly rather than triggering a 500.

### Testing Security

- POST missing CSRF token is rejected when CSRF is enabled.
- Unauthenticated users cannot submit the create book form if the endpoint requires authentication.
- Unauthorized users cannot edit someone else's book.
- Sending extra fields like `createdBy`, `ownerId`, or `status` does not alter server-managed values.
- Users cannot select categories outside their permitted tenant/scope.

## Common Implementation Mistakes

- **Binding directly to JPA entity:** clients can submit unintended fields. Use an allowlisted Form DTO.
- **Placing `BindingResult` in the wrong position:** Spring fails to associate errors with the form object. Place it immediately after the corresponding `@Valid` parameter.
- **Forgetting `@Valid`:** Bean Validation does not run as expected. Add the annotation on the form parameter and configure a validation provider.
- **Forgetting to reload category list when returning the form:** dropdowns become empty after an error. Supply reference data in every re-render branch.
- **Creating a new form object on error:** loses user input. Keep the bound object and `BindingResult`.
- **Validating only in JavaScript:** direct requests can bypass it. Always validate on the server.
- **Putting all rules in the Controller:** Controller becomes hard to test and reuse. Move business rules to use cases/Model.
- **Using a simple regex to declare an ISBN valid:** skips checksum verification. Use an ISBN-compliant value object/validator.
- **Checking ISBN existence only in the application:** two concurrent requests can still insert duplicates. Add a database unique constraint and map the error.
- **Catching every exception and returning a form error:** technical failures are misrepresented as user mistakes. Map only known errors; use a centralized exception handler.
- **Redirecting on validation failure:** easily loses `BindingResult` and form data. Re-render in the same request or use intentional error-persistence mechanisms.
- **Skipping PRG after success:** refresh can re-submit POST. Redirect to GET after saving.
- **Assuming PRG prevents all duplicate submits:** two concurrent POSTs can still happen. Use idempotency/unique constraints where needed.
- **Missing CSRF protection:** forms using session cookies can be exploited. Enable and include CSRF tokens.
- **Relying solely on color for error messages:** screen-reader users cannot perceive them. Use text, labels, and proper ARIA attributes.
- **Returning exception details to the browser:** can expose SQL or internal structure. Use error codes and public messages.

## Process for Implementing a Book Management Form

When adding a create or edit book feature, follow this order:

1. **Identify the use case:** creating a book, editing metadata, or changing circulation status?
2. **Design the Form DTO:** include only fields users are allowed to submit.
3. **Define input validation:** required fields, lengths, data types, formats, and bounds.
4. **Identify business rules:** unique ISBN, active category, actor permissions, and book status.
5. **Create use case/command:** convert form data into the application contract.
6. **Place data access in repository:** query categories, check ISBN, and save aggregate.
7. **Define transactions:** wrap data-writing use cases.
8. **Design error branches:** binding, validation, business rejection, security, and technical failure.
9. **Design View:** bind fields, preserve input, display errors, and support accessibility.
10. **Finalize PRG:** redirect on success, re-render form on fixable input/business errors.
11. **Test:** unit, MockMvc, repository integration, and browser flows.
12. **Review security:** CSRF, authorization, mass assignment, tenant scope, and safe logging.

## Review Checklist

- Form object is separate from entity/domain model and accepts only allowed fields.
- Binding and Bean Validation run at the Controller boundary.
- `BindingResult` is placed immediately after the validated form object.
- Reference data is reloaded on every form-rendering branch.
- User-entered values are preserved on error.
- Business rules are enforced in the application/domain layer.
- Business errors are mapped to field/global errors with stable codes.
- Technical errors are not presented as input mistakes.
- Success uses Post/Redirect/Get.
- ISBN uniqueness is protected in both application and database.
- CSRF and authorization are checked server-side.
- Templates escape data and present errors accessibly.
- Tests cover binding, validation, business rejection, success, redirect, and security.

## Self-Check Questions

1. Why should Form DTOs be separated from JPA entities?
2. How does a binding error differ from a Bean Validation error?
3. Why must `BindingResult` appear immediately after the `@Valid` parameter?
4. Why must the category list be reloaded when re-rendering a form after an error?
5. At which layers should the unique ISBN rule be checked?
6. Why does checking `existsByIsbn()` not replace a database unique constraint?
7. When do you use a field error versus a global error?
8. Why do validation failures usually re-render the form while successes redirect?
9. What problem does PRG solve, and what does it not solve?
10. What protections are needed when submitting forms using session cookies?

The form submission flow in MVC is a coordination between binding, validation, business rules, persistence, and UI feedback. The Controller receives and orchestrates; the Form DTO defines input data; the Model/use case enforces rules; the Repository persists; and the View displays values and errors. When errors are properly categorized, user data is preserved, PRG is used on success, and security is verified server-side, book management forms remain usable, testable, and preserve data integrity.
