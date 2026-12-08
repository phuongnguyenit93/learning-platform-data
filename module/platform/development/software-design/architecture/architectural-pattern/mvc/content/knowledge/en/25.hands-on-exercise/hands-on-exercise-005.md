# Migrating an Interactive MVC Flow to a Web MVC Flow

In this hands-on exercise, you will migrate the **add a book** flow from a Java Swing desktop interface to a web application using Spring MVC and Thymeleaf. The goal is to preserve existing business rules and use cases while replacing how interactions are received and data is presented to suit HTTP and browsers.

This is an exercise in MVC architecture, not a complete rebuild of a library management system. You will work through one complete flow: opening the form, entering data, submitting a request, validating input, applying business rules, saving the book, and either displaying errors or navigating to the detail page.

After this exercise, you should be able to:

- identify which parts of a desktop application can be retained when moving to the web;
- design boundaries between Web Controller, Form DTO, Application Service, Domain Model, and Repository;
- map UI events to HTTP GET/POST;
- handle binding, Bean Validation, and business errors;
- re-render the form while preserving user-entered data;
- use Post/Redirect/Get after saving successfully;
- secure forms with authentication, authorization, and CSRF;
- test the Controller and use cases at appropriate boundaries.

## Context and Problem Requirements

Suppose the desktop library management application already has an add-book screen. Users enter title, author, ISBN, publication date, and category, then click the **Save** button. The desktop Controller handles the event, invokes the `CreateBook` use case, and shows the result via a dialog or by refreshing the list.

You are tasked with migrating this flow to a web application. Users will open `/books/new`, fill in the data in the browser, and submit `POST /books`. The application must validate the data, create the book, and redirect the user to the detail page upon success.

### Business Rules of the Exercise

Apply the following rules throughout the exercise:

1. Title and author name must not be blank.
2. Title is at most 200 characters; author name is at most 120 characters.
3. The ISBN must be normalized and have a valid checksum per the ISBN-10 or ISBN-13 standards supported by the application.
4. The ISBN must not duplicate another book.
5. The publication date must not be in the future.
6. The category must exist and be active.
7. The user must be authenticated and authorized to add books within their library's scope.
8. `createdBy`, `ownerId`, moderation status, and record creation metadata are determined by the server; the browser must not decide these values.

Rules 1, 2, and part of rule 5 can be checked on the Form DTO for early feedback. Rules for ISBN, category, permissions, and uniqueness must still be verified in the use case/domain/persistence because they depend on current data and state.

## What Stays and What Changes?

When migrating a desktop UI to the web, do not carry `JFrame`, `JPanel`, or `ActionListener` directly into the web Controller. Retain UI-independent business logic and swap the adapter that receives and returns interactions.

| Current Desktop Component | Web Migration Approach | Reason |
|---|---|---|
| `Book` and `Isbn` | Keep Domain Model if independent of Swing | Book rules do not depend on UI type |
| `CreateBookService` / `CreateBookUseCase` | Keep use case contract | The same create-book action can be called from desktop, web, or API |
| `BookRepository` | Keep port; reuse adapter if appropriate | Persistence should not depend on UI |
| `JTextField` and `JComboBox` | Replace with HTML input/select and `BookForm` | Browsers submit data over HTTP |
| `ActionListener` on Save button | Replace with `POST /books` route and Controller method | HTTP requests are the entry point of web interaction |
| `JOptionPane` error dialogs | Replace with field errors, global errors, or error pages | Errors must align with form/HTTP contracts |
| `JTable` or desktop list | Replace with View Model and HTML templates | Web Views only render prepared data |
| Component state inside windows | Use URLs, request models, flash attributes, or suitable client state | Web request lifecycle differs from desktop window lifecycle |

Business rules must not be moved into JavaScript or the Controller merely because the UI changed. The Web Controller is a new adapter for the same use case.

## Target Architecture

Web flow after migration:

```mermaid
flowchart TD
    A[Browser: HTML Form] -->|GET /books/new| B[Spring Security]
    B --> C[DispatcherServlet]
    C --> D[BookWebController]
    D --> E[BookForm + Reference Data]
    E --> F[Thymeleaf View]
    F --> A
    A -->|POST /books + CSRF| B
    B --> C
    C --> D
    D --> G[Binding + Bean Validation]
    G -->|Invalid| F
    G -->|Valid| H[CreateBookUseCase]
    H --> I[Book Domain Model]
    H --> J[BookRepository]
    J --> K[(Database)]
    K --> J
    H --> L[BookId / Result]
    L --> D
    D -->|Redirect /books/{id}| A
```

In this diagram, `BookForm` is the input contract of the web UI; it is not the Domain Model. `CreateBookUseCase` still coordinates business logic. `BookRepository` handles storage. Thymeleaf only renders data and errors.

### Routes to Implement

| HTTP Method | URL | Purpose | Result |
|---|---|---|---|
| GET | `/books/new` | Display add-book form | View `books/form` |
| POST | `/books` | Validate and create book | Re-render form on error; redirect on success |
| GET | `/books/{id}` | Display book details | View `books/detail` |

Never use GET to create or modify data. GET must be safe so browsers, proxies, or crawlers can re-request it without side effects.

## Preparing Application Contracts

Before writing the Controller, identify the use case and the ports it requires. You may already have equivalent types in the desktop application; reuse matching contracts rather than creating a web-specific copy of business logic.

### Command and Use Case

```java
public record CreateBookCommand(
        String title,
        String author,
        String isbn,
        LocalDate publishedOn,
        CategoryId categoryId,
        UserId actorId) {
}
```

```java
public interface CreateBookUseCase {
    BookId handle(CreateBookCommand command);
}
```

`actorId` is obtained from the server-authenticated identity, never from a hidden input submitted by the browser. If the existing use case already accepts an `ActorContext` or principal abstraction, use the existing contract.

### Repositories and Business Exceptions

```java
public interface BookRepository {
    boolean existsByIsbn(Isbn isbn);
    Book save(Book book);
}

public interface CategoryRepository {
    Optional<Category> findActiveById(CategoryId id);
}
```

The use case should distinguish at least these business outcomes:

| Business Error | Meaning | How UI Can Respond |
|---|---|---|
| `DuplicateIsbnException` | ISBN is already used | Attach error to ISBN field |
| `InactiveCategoryException` | Category is no longer selectable | Attach error to category field or whole form |
| `BookPermissionDeniedException` | User lacks permission to create a book in this scope | Return access-denied page/response |
| `InvalidIsbnException` | ISBN fails domain rules | Attach error to ISBN field |

Database errors, timeouts, or programming bugs are not input errors. They must be logged and handled at the technical error boundary.

### Action Item 1

Open the use case currently called by the desktop Controller and answer:

1. What inputs does the use case receive?
2. Which data must come from server identity/context?
3. Which rules reside in the Domain Model?
4. What operations does the Repository provide?
5. Which business errors does the use case raise?

Record your answers in your design notes. Do not start by copying logic from `ActionListener` into a Controller method.

## Step 1: Create the Form DTO for the Web UI

Create `BookForm` in a web adapter package, such as `ui.web.book`. Include only fields the user is allowed to enter.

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
    private String isbn;

    @NotNull(message = "Publication date is required")
    @PastOrPresent(message = "Publication date must not be in the future")
    private LocalDate publishedOn;

    @NotNull(message = "Please select a category")
    private Long categoryId;

    // Add JavaBean getters and setters.
}
```

The example annotations use Jakarta Bean Validation in Spring Boot 3. With Spring Boot 2, the package may be `javax.validation`. Add the corresponding validation dependency if the project does not have it yet.

`BookForm` does not contain `id`, `ownerId`, `createdBy`, `status`, `version`, or `approved`. Those values are managed by the server/use case. If an edit screen needs an ID, read the ID from the path and verify permission on the resource; do not bind an ID from the form and trust it.

### Validating ISBN

`@Size` only checks length. You can add a custom constraint or validate via `Isbn.parse()` in the use case to verify the checksum and normalize the ISBN. Do not rely on a simple character regex and treat the ISBN as valid.

If the Form DTO uses `@Pattern` to reject invalid characters, keep the same rule in the Domain Model. Client validation can provide quick feedback, but the server remains the final authority.

### Action Item 2

- Create `BookForm` with the fields above.
- Add getters/setters or constructors compatible with Spring MVC's data binder.
- Add validation for required fields, length, and publication date.
- Write a test proving the form does not accept internal fields like `ownerId` and `createdBy`.
- Verify that invalid date binding errors are recorded in `BindingResult`.

## Step 2: Create the Web Controller

The web Controller does not extend the Swing Controller and does not access repositories directly. It receives requests, prepares data for the View, converts the Form DTO into a command, invokes the use case, and selects the response.

```java
@Controller
@RequestMapping("/books")
public class BookWebController {
    private final CreateBookUseCase createBook;
    private final ListActiveCategoriesQuery listCategories;

    public BookWebController(
            CreateBookUseCase createBook,
            ListActiveCategoriesQuery listCategories) {
        this.createBook = createBook;
        this.listCategories = listCategories;
    }

    @GetMapping("/new")
    public String newForm(
            @AuthenticationPrincipal AppPrincipal principal,
            Model model) {
        model.addAttribute("bookForm", new BookForm());
        addReferenceData(principal, model);
        return "books/form";
    }

    private void addReferenceData(AppPrincipal principal, Model model) {
        model.addAttribute(
                "categories", listCategories.handle(principal.userId()));
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("bookForm") BookForm form,
            BindingResult bindingResult,
            @AuthenticationPrincipal AppPrincipal principal,
            Model model,
            RedirectAttributes redirectAttributes) {

        if (bindingResult.hasErrors()) {
            addReferenceData(principal, model);
            return "books/form";
        }

        try {
            BookId id = createBook.handle(new CreateBookCommand(
                    form.getTitle(),
                    form.getAuthor(),
                    form.getIsbn(),
                    form.getPublishedOn(),
                    new CategoryId(form.getCategoryId()),
                    principal.userId()));

            redirectAttributes.addFlashAttribute(
                    "successMessage", "Book added successfully.");
            return "redirect:/books/" + id.value();
        } catch (DuplicateIsbnException ex) {
            bindingResult.rejectValue(
                    "isbn", "book.isbn.duplicate",
                    "This ISBN is already in use.");
            addReferenceData(principal, model);
            return "books/form";
        }
    }
}
```

This is a skeleton for you to complete; types such as `AppPrincipal`, `CategoryId`, commands, queries, and exceptions must match your application. The `BindingResult` parameter must immediately follow the `@Valid` object. If misplaced, Spring will not attach errors to the right form object.

The Controller only catches known business errors that can be corrected on the form. Do not catch every `RuntimeException` and display it as an ISBN error. Let technical errors propagate to a centralized handler.

### Note on Transactions and Unique Constraints

The use case should check for duplicate ISBNs to return early errors, yet the database must still enforce a unique constraint on the normalized ISBN to prevent two concurrent requests from creating the same ISBN. The persistence adapter must map that exact unique constraint to the business exception.

With JPA, constraints may only be detected at flush or commit time. If the exception occurs during transaction commit after the use case method returns, a `catch` block inside the Controller may not intercept it at the expected spot. Place the translation of the specific constraint into `DuplicateIsbnException` at the appropriate transaction/persistence boundary; do not translate every integrity error into an ISBN error.

### Action Item 3

- Create `BookWebController` with GET `/books/new` and POST `/books`.
- Inject the use case and active categories query via constructor.
- Retrieve the actor from `AppPrincipal`.
- On binding/validation error, reload categories and render the form.
- On duplicate ISBN, add a field error to `isbn` and re-render the form.
- On success, redirect to `/books/{id}` and add a flash message.
- Do not put repositories or JPA entities in the Controller.

## Step 3: Create the Thymeleaf View

Create template `templates/books/form.html`. The template receives `bookForm` and `categories`; it does not query the database or call use cases.

```html
<!DOCTYPE html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Add Book</title>
</head>
<body>
  <main>
    <h1>Add Book</h1>

    <form th:action="@{/books}" th:object="${bookForm}" method="post">
      <div>
        <label for="title">Title</label>
        <input id="title" type="text" th:field="*{title}"
               th:attr="aria-invalid=${#fields.hasErrors('title')}"
               aria-describedby="title-error">
        <p id="title-error" th:if="${#fields.hasErrors('title')}"
           th:errors="*{title}"></p>
      </div>

      <div>
        <label for="author">Author</label>
        <input id="author" type="text" th:field="*{author}"
               th:attr="aria-invalid=${#fields.hasErrors('author')}"
               aria-describedby="author-error">
        <p id="author-error" th:if="${#fields.hasErrors('author')}"
           th:errors="*{author}"></p>
      </div>

      <div>
        <label for="isbn">ISBN</label>
        <input id="isbn" type="text" th:field="*{isbn}"
               th:attr="aria-invalid=${#fields.hasErrors('isbn')}"
               aria-describedby="isbn-error">
        <p id="isbn-error" th:if="${#fields.hasErrors('isbn')}"
           th:errors="*{isbn}"></p>
      </div>

      <div>
        <label for="publishedOn">Publication Date</label>
        <input id="publishedOn" type="date" th:field="*{publishedOn}"
               th:attr="aria-invalid=${#fields.hasErrors('publishedOn')}"
               aria-describedby="publishedOn-error">
        <p id="publishedOn-error"
           th:if="${#fields.hasErrors('publishedOn')}"
           th:errors="*{publishedOn}"></p>
      </div>

      <div>
        <label for="categoryId">Category</label>
        <select id="categoryId" th:field="*{categoryId}"
                th:attr="aria-invalid=${#fields.hasErrors('categoryId')}"
                aria-describedby="categoryId-error">
          <option value="">-- Select category --</option>
          <option th:each="category : ${categories}"
                  th:value="${category.id}"
                  th:text="${category.name}"></option>
        </select>
        <p id="categoryId-error"
           th:if="${#fields.hasErrors('categoryId')}"
           th:errors="*{categoryId}"></p>
      </div>

      <div th:if="${#fields.hasGlobalErrors()}">
        <p th:each="error : ${#fields.globalErrors()}"
           th:text="${error}"></p>
      </div>

      <button type="submit">Save book</button>
      <a th:href="@{/books}">Cancel</a>
    </form>
  </main>
</body>
</html>
```

When Spring Security and Thymeleaf are integrated via `RequestDataValueProcessor`, `th:action` on a POST form automatically adds the CSRF hidden field. If the project lacks this integration, include the token using the `_csrf` request attribute per your configuration. Do not add both mechanisms at once.

`th:field` binds inputs to the Form DTO and preserves bound values when re-rendering the form. `th:errors` renders field errors. `th:text` escapes messages in text context; never render unescaped raw HTML for user-supplied or exception-supplied content.

### Action Item 4

- Create `books/form.html` with all five fields.
- Display errors next to their corresponding fields.
- Display global form errors if any.
- Keep labels linked to inputs and add `aria-invalid`/`aria-describedby` where appropriate.
- Verify the final HTML contains the CSRF token exactly once when Spring Security is enabled.
- Do not use JavaScript as the final enforcement for business rules.

## Step 4: Protect Routes and Forms

For forms using session cookies, enable CSRF protection. Spring Security enables CSRF by default in standard configurations; do not disable it merely because requests are HTML forms or JSON APIs.

Abbreviated Spring Security 6 configuration example:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/css/**", "/images/**").permitAll()
                    .requestMatchers("/books/**").authenticated()
                    .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
}
```

This example keeps CSRF enabled by default. In a real application, book creation permissions should be checked against a specific policy, such as `BOOK_CREATE` within the actor's tenant/library. `authenticated()` only confirms the user is logged in; it does not prove they are authorized to create books.

The use case must verify permissions and confirm the category belongs to the user's permitted scope. Hiding buttons or populating the dropdown only with permitted categories is insufficient because requests can be crafted manually.

### Action Item 5

- Require authentication for `/books/**`.
- Keep CSRF protection on POST.
- Enforce book-creation permissions in the use case/policy.
- Obtain the actor from the authenticated principal.
- Verify `categoryId` belongs to the user's allowed scope.
- Test submitting POST without a CSRF token and verify the request is rejected.

## Step 5: Handle Technical Errors Separately from Form Errors

Not every error should re-render `books/form`. For example:

- blank title: validation error, return form with `title` error;
- duplicate ISBN: business rejection, return form with `isbn` error;
- inactive category: business rejection, return form with `categoryId` error;
- database timeout: technical error, return a service error page;
- unauthenticated: security flow redirects to login or returns 401;
- insufficient permissions: return 403 or access-denied page.

A `@ControllerAdvice` can map technical errors to a generic error page:

```java
@ControllerAdvice
public class WebExceptionHandler {
    @ExceptionHandler(BookStorageUnavailableException.class)
    public ModelAndView storageUnavailable() {
        ModelAndView view = new ModelAndView("errors/service-unavailable");
        view.setStatus(HttpStatus.SERVICE_UNAVAILABLE);
        view.addObject("message",
                "Storage service is temporarily unavailable. Please try again later.");
        return view;
    }
}
```

Real handlers must log the exception server-side via configured logging/observability. Never return stack traces, SQL statements, table names, internal hostnames, or credentials to the browser.

### Action Item 6

Create an error mapping table for the create-book flow. For each error, specify:

- the layer raising the error;
- a stable error code;
- whether the error attaches to a field or the whole form;
- the HTTP status or View to return;
- what information may be shown to the user;
- what information must only be logged server-side.

Then verify that the Controller catches only business errors fixable on the form and that technical errors go through the appropriate handler.

## Step 6: Complete Post/Redirect/Get

When book creation succeeds, the Controller redirects to the detail page:

```text
POST /books
  -> CreateBookUseCase.handle(command)
  -> commit transaction
  -> redirect:/books/42

GET /books/42
  -> GetBookDetailsQuery.handle(42, actorId)
  -> render books/detail
```

Redirecting ensures refreshing the result page executes a GET rather than resubmitting POST. Use a flash attribute to show the success message on the next request.

PRG does not by itself prevent two concurrent POSTs or client retries when the client is unsure whether the previous request committed. For creation operations prone to duplication, consider idempotency keys or appropriate unique constraints.

### Action Item 7

- Create the GET `/books/{id}` route and query returning a detail DTO.
- After saving successfully, redirect to that route.
- Display the flash message on the detail page.
- Refresh the detail page and verify no duplicate record is created.
- Try submitting two requests creating the same ISBN and verify the database does not store duplicates.

## Step 7: Test Each Boundary

You do not need to test everything through a browser. Each layer has a suitable test type.

| Layer | Test Type | What to Verify |
|---|---|---|
| Form DTO | Validation unit test | Blank title, excessive length, and future dates are rejected |
| Domain Model | Unit test | ISBN checksum, book state, and invariants |
| Application Service | Unit test with fake/mock repository | Rules, permissions, results, and business errors |
| Web Controller | MockMvc / `@WebMvcTest` | Binding, View, field errors, redirect, and use case invocation |
| Repository adapter | Integration test with database | Unique constraint, queries, transactions, and mapping |
| Browser | E2E test | User walks through form, fixes errors, and completes flow |

### Testing Form Validation

Example test for POST with a blank title:

```java
mockMvc.perform(post("/books")
        .with(authentication(testAuthentication))
        .with(csrf())
        .param("title", "")
        .param("author", "Nguyen An")
        .param("isbn", "9786041234567")
        .param("publishedOn", "2025-06-01")
        .param("categoryId", "3"))
    .andExpect(status().isOk())
    .andExpect(view().name("books/form"))
    .andExpect(model().attributeHasFieldErrors("bookForm", "title"));

verifyNoInteractions(createBook);
```

`testAuthentication` is an Authentication containing a test `AppPrincipal` matching the `@AuthenticationPrincipal` parameter; tests need Spring Security MockMvc support configured. If the project uses a different principal, create a test principal matching your configuration. The test's goal is to prove validation errors do not invoke the use case.

### Minimum Required Tests

1. GET `/books/new` returns the right View, with `bookForm` and the category list.
2. POST missing title returns the form with a `title` error.
3. POST with a malformed date returns the form with a binding error.
4. POST with a duplicate ISBN returns the form with an `isbn` error.
5. POST with an inactive category does not create a book.
6. Valid POST calls the use case with the actor from the principal and redirects to `/books/{id}`.
7. POST without a CSRF token is rejected when CSRF is enabled.
8. Users without permission cannot create books in out-of-scope libraries.
9. The unique constraint prevents two concurrent requests from creating the same ISBN.
10. Database errors map to a technical error page/response, not a field error.

## Implementation Checklist

Carry out the following tasks in order. Check off each item in your repository or practice notes as you finish it.

### Part A — Inspect the Existing Desktop Flow

- [ ] Locate the desktop View displaying the add-book form.
- [ ] Identify the listener/Action handling the Save button.
- [ ] Find the use case/service called by the listener.
- [ ] Identify the related Domain Model and Repository.
- [ ] Diagram the current flow from user event to outcome.
- [ ] Document which logic is misplaced in the desktop View or Controller.

### Part B — Build the Web Adapter

- [ ] Create `BookForm` and validation.
- [ ] Create `BookWebController` with GET `/books/new`.
- [ ] Create template `books/form.html`.
- [ ] Create POST `/books` and map the Form DTO to a command.
- [ ] Reuse the existing use case.
- [ ] Do not duplicate business rules in the web Controller.

### Part C — Finalize Errors and Security

- [ ] Display binding/validation errors next to inputs.
- [ ] Display business rejections such as duplicate ISBN.
- [ ] Reload category data on every form-rendering branch.
- [ ] Include CSRF tokens per Spring Security integration.
- [ ] Verify server-side authentication and authorization.
- [ ] Separate technical errors from user errors.

### Part D — Complete and Test

- [ ] Use PRG after creating a book successfully.
- [ ] Create the book detail page.
- [ ] Write unit tests for the Form DTO and Domain Model.
- [ ] Write MockMvc tests for request branches.
- [ ] Write repository integration tests for the unique constraint.
- [ ] Run a browser flow to verify the end-to-end experience.

## Acceptance Criteria

The exercise is considered complete when all of the following conditions are met:

| Area | Pass Condition |
|---|---|
| Architecture | Web Controller does not depend on Swing components and does not access the database directly |
| Reuse | Domain Model/use case/repository contracts are reused if UI-independent; no duplicated business rules |
| Form contract | `BookForm` accepts only fields users are permitted to enter |
| Validation | Binding and validation errors appear on the right fields |
| Business rules | Duplicate ISBN and inactive category are rejected on the server |
| Persistence | Unique constraint protects ISBN against concurrent requests |
| View | Entered values are preserved when the form has errors; category dropdown is reloaded |
| HTTP | Successful POST redirects to GET on the detail page |
| Security | CSRF, authentication, and authorization are enforced on the server |
| Error handling | Technical errors are not presented as input errors and do not leak internal details |
| Testing | Unit, controller, and repository integration tests cover key branches |

## Suggested Package Organization After Migration

A reference layout:

```text
com.example.library/
  domain/
    book/
      Book.java
      Isbn.java
      BookRepository.java
      DuplicateIsbnException.java
  application/
    book/
      CreateBookCommand.java
      CreateBookUseCase.java
      CreateBookService.java
      GetBookDetailsQuery.java
    category/
      ListActiveCategoriesQuery.java
  infrastructure/
    persistence/
      JpaBookRepositoryAdapter.java
      SpringDataBookRepository.java
  ui/
    web/
      book/
        BookWebController.java
        BookForm.java
        BookFormMapper.java
      error/
        WebExceptionHandler.java
  resources/
    templates/
      books/
        form.html
        detail.html
```

This is an illustrative layout, not a requirement to create the exact same packages. Prefer your project's existing conventions while keeping dependency directions clear.

## Extensions After Completing the Basic Flow

Once the create-book flow is working, pick one or more extensions:

### Extension 1 — Edit Book

Add GET `/books/{id}/edit` and POST `/books/{id}`. Use `EditBookForm`, verify permission on the book, handle duplicate ISBNs excluding the record currently being edited, and use `@Version` or an equivalent mechanism to detect concurrent updates.

### Extension 2 — Return Errors via REST API

Create `POST /api/books` accepting a JSON DTO. Reuse the same `CreateBookUseCase`, but return a response DTO or `ProblemDetail`. Validation errors can return 400/422 per contract; duplicate ISBN can return 409. Do not duplicate the use case just because the adapter returns JSON.

### Extension 3 — Search and Pagination

Add GET `/books?query=...&page=...`. Move search and pagination into a Query Service/Repository; do not load all books and filter inside the template. Cap page size and allowlist sort fields.

### Extension 4 — ISBN Concurrency Testing

Send two concurrent requests with the same ISBN and verify only one succeeds. The other receives the mapped business error. This test requires a real database matching the deployment environment's constraint and transaction semantics.

## Common Mistakes When Migrating Desktop MVC to Web MVC

- **Porting the desktop Controller verbatim to the web:** listeners and component state do not match request lifecycles. Design the web Controller around HTTP.
- **Putting all business logic into `@PostMapping`:** the Controller bloats and becomes non-reusable. Call the existing use case.
- **Binding directly to Domain Entity/JPA Entity:** risks mass assignment and exposes internal fields. Use a Form DTO.
- **Using sessions to store long-lived form state:** creates hard-to-sync state and hurts scalability. Use request models/flash attributes for short-term needs; durable data belongs in Model/persistence.
- **Replacing `JOptionPane` with one generic alert:** loses error context. Use field/global errors or appropriate error pages.
- **Forgetting to reload categories on validation error:** the template lacks reference data. Reload it on every form-rendering branch.
- **Redirecting immediately on validation error:** easily loses `BindingResult` and user input. Re-render the form in the same request or design an explicit error persistence mechanism.
- **Omitting PRG after success:** refreshing may resubmit POST. Redirect to GET.
- **Trusting client validation:** requests can bypass JavaScript. The server must validate again.
- **Disabling CSRF because the form has authentication:** session cookies remain vulnerable to CSRF. Keep proper CSRF protection.
- **Hiding buttons instead of enforcing authorization:** endpoints can still be called directly. The use case must verify permissions.
- **Assuming pre-save ISBN checking is enough:** race conditions exist. Databases need unique constraints.
- **Catching every exception in the Controller:** technical errors get treated as input errors. Map exceptions by error type.
- **Testing only through the browser:** business bugs become hard to isolate. Add unit and integration tests at each boundary.

## Post-Practice Self-Assessment

Answer in your own words rather than merely picking buzzwords:

1. Why can the Domain Model and use cases be retained when migrating from Swing to Spring MVC?
2. Why shouldn't an `ActionListener` be turned into a shared object inside the web Controller?
3. How does `BookForm` differ from `Book` in responsibility and lifecycle?
4. Where should actor data come from, and why shouldn't it be accepted from a hidden input?
5. When validation fails, why must you return the form along with `BindingResult` and the category list?
6. Is a duplicate ISBN a binding error, input validation error, or business rejection? Why?
7. Why is a unique constraint needed even though the use case already calls `existsByIsbn()`?
8. What problem does PRG prevent, and which scenario can it not prevent?
9. What two different things do CSRF and authorization protect?
10. Which tests prove Controller wiring is correct, and which tests prove the database constraint is correct?

## Expected Outcome

Upon completion, the application has a working web create-book flow independent of the desktop UI. The browser sends requests to `BookWebController`; the Controller binds and validates `BookForm`; the existing use case enforces rules; the repository persists data; and the View displays errors or the detail page. Business logic remains in the Model/application layer, while HTTP and Thymeleaf act as a new UI adapter.

A successful migration is not measured by the number of Spring classes created, but by the fact that the same use case can be invoked from multiple adapters without duplicating rules. When these boundaries are clear, the application can continue supporting desktop, web, or REST APIs while maintaining a single consistent source of business rules.
